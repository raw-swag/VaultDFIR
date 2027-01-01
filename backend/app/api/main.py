"""FastAPI application for VaultDFIR Phase 2."""

import base64
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.ai.service import AIService
from app.auth.service import AuthStore, User
from app.cases.service import CaseStore
from app.compliance import generate_bsa_63_annex_draft, generate_certin_draft
from app.core.config import Settings
from app.core.db import get_database_url, verify_postgres_connection
from app.core.pg_forensics import PgAIService, PgForensicsService, PgTimelineStore
from app.core.pg_stores import PgAuthStore, PgCaseStore, PgCustodyLog, PgVaultStore
from app.custody.service import CustodyLog
from app.evidence.vault import VaultStore
from app.export import ExportRequest, build_export_package, generate_case_report
from app.forensics.service import ForensicsService
from app.timeline.service import TimelineStore


class LoginRequest(BaseModel):
    username: str
    password: str


class CreateCaseRequest(BaseModel):
    case_id: str
    title: str


class IngestEvidenceRequest(BaseModel):
    filename: str
    content_b64: str
    expected_sha256: str | None = None


class InvestigateRequest(BaseModel):
    question: str
    q: str | None = None
    host: str | None = None
    event_code: int | None = None
    max_events: int = 30


class ReviewFindingRequest(BaseModel):
    decision: Literal["verified", "rejected"]


def create_app(vault_root: Path | None = None) -> FastAPI:
    settings = Settings.from_env()
    root = vault_root or settings.vault_root

    dsn = get_database_url()
    if dsn is not None:
        verify_postgres_connection(dsn)
        auth_store: AuthStore | PgAuthStore = PgAuthStore(dsn)
        case_store: CaseStore | PgCaseStore = PgCaseStore(dsn)
        vault_store: VaultStore | PgVaultStore = PgVaultStore(root, dsn)
        custody_log: CustodyLog | PgCustodyLog = PgCustodyLog(dsn)
    else:
        auth_store = AuthStore()
        case_store = CaseStore()
        vault_store = VaultStore(root)
        custody_log = CustodyLog()

    if settings.environment == "dev":
        auth_store.create_user("u-admin", "admin", "admin-pass", "admin")
        auth_store.create_user("u-inv", "alice", "secret-pass", "investigator")
        auth_store.create_user("u-view", "bob", "viewer-pass", "viewer")

    if dsn is not None:
        timeline_store: TimelineStore = PgTimelineStore(dsn)
        forensics_service: ForensicsService = PgForensicsService(
            timeline_store, custody_log, dsn  # type: ignore[arg-type]
        )
        ai_service: AIService = PgAIService(
            timeline_store, custody_log, dsn  # type: ignore[arg-type]
        )
    else:
        timeline_store = TimelineStore()
        forensics_service = ForensicsService(timeline_store, custody_log)  # type: ignore[arg-type]
        ai_service = AIService(timeline_store, custody_log)  # type: ignore[arg-type]

    app = FastAPI(title="VaultDFIR API", version="0.4.0")
    if settings.environment == "dev":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[
                "http://127.0.0.1:5173",
                "http://localhost:5173",
            ],
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Accept"],
        )
    app.state.auth_store = auth_store
    app.state.case_store = case_store
    app.state.vault_store = vault_store
    app.state.custody_log = custody_log
    app.state.timeline_store = timeline_store
    app.state.forensics_service = forensics_service
    app.state.ai_service = ai_service

    def get_current_user(
        authorization: Annotated[str | None, Header()] = None,
    ) -> User:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="missing bearer token",
            )
        token = authorization.removeprefix("Bearer ").strip()
        user = auth_store.authenticate(token)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="invalid token",
            )
        return user

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/auth/login")
    def login(body: LoginRequest) -> dict[str, str]:
        token = auth_store.login(body.username, body.password)
        if token is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="invalid credentials",
            )
        return {"access_token": token, "token_type": "bearer"}

    @app.post("/cases", status_code=status.HTTP_201_CREATED)
    def create_case(
        body: CreateCaseRequest,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, str]:
        if user.role not in ("admin", "investigator"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")
        try:
            case = case_store.create_case(body.case_id, body.title, user.user_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        custody_log.append(case.case_id, "CASE_CREATED", user.user_id)
        return {"case_id": case.case_id, "title": case.title}

    @app.get("/cases")
    def list_cases(user: Annotated[User, Depends(get_current_user)]) -> list[dict[str, str]]:
        return [
            {"case_id": c.case_id, "title": c.title}
            for c in case_store.list_for_user(user.user_id)
        ]

    @app.post("/cases/{case_id}/evidence", status_code=status.HTTP_201_CREATED)
    def ingest_evidence(
        case_id: str,
        body: IngestEvidenceRequest,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if user.role not in ("admin", "investigator"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        try:
            raw = base64.b64decode(body.content_b64, validate=True)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="invalid base64"
            ) from exc
        try:
            rec = vault_store.ingest_bytes(case_id, body.filename, raw, body.expected_sha256)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        custody_log.append(case_id, "EVIDENCE_INGESTED", user.user_id, rec.evidence_id)
        return {
            "evidence_id": rec.evidence_id,
            "sha256_hex": rec.sha256_hex,
            "size_bytes": rec.size_bytes,
        }

    @app.get("/cases/{case_id}/evidence")
    def list_evidence(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> list[dict[str, object]]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        return [
            {
                "evidence_id": item.evidence_id,
                "case_id": item.case_id,
                "filename": item.filename,
                "sha256_hex": item.sha256_hex,
                "size_bytes": item.size_bytes,
            }
            for item in vault_store.list_case(case_id)
        ]

    @app.get("/cases/{case_id}/evidence/{evidence_id}")
    def get_evidence(
        case_id: str,
        evidence_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        item = vault_store.get(evidence_id)
        if item is None or item.case_id != case_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="evidence not found")
        try:
            res = vault_store.read_verified_bytes(evidence_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        if res is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="evidence not found")
        _, data = res
        custody_log.append(case_id, "EVIDENCE_ACCESSED", user.user_id, evidence_id)
        return {
            "evidence_id": item.evidence_id,
            "case_id": item.case_id,
            "filename": item.filename,
            "sha256_hex": item.sha256_hex,
            "size_bytes": item.size_bytes,
            "content_b64": base64.b64encode(data).decode("ascii"),
        }

    @app.post("/cases/{case_id}/evidence/{evidence_id}/verify")
    def verify_evidence(
        case_id: str,
        evidence_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        rec = vault_store.get(evidence_id)
        if rec is None or rec.case_id != case_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="evidence not found")
        passed, reason = vault_store.verify(evidence_id)
        custody_log.append(case_id, "EVIDENCE_VERIFIED", user.user_id, evidence_id)
        return {"evidence_id": evidence_id, "passed": passed, "reason": reason}

    @app.get("/cases/{case_id}/custody")
    def get_custody(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> list[dict[str, object]]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        return [
            {
                "seq": e.seq,
                "action": e.action,
                "actor_id": e.actor_id,
                "evidence_id": e.evidence_id,
                "prev_hash": e.prev_hash,
                "entry_hash": e.entry_hash,
            }
            for e in custody_log.list_case(case_id)
        ]

    @app.get("/cases/{case_id}/custody/verify")
    def verify_custody(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        valid, reason = custody_log.verify_chain(case_id)
        entries = custody_log.list_case(case_id)
        return {"valid": valid, "entry_count": len(entries), "reason": reason}

    @app.post("/cases/{case_id}/evidence/{evidence_id}/parse")
    def parse_evidence(
        case_id: str,
        evidence_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        rec = vault_store.get(evidence_id)
        if rec is None or rec.case_id != case_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="evidence not found")
        passed, reason = vault_store.verify(evidence_id)
        if not passed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"evidence integrity check failed before parse: {reason}",
            )
        run = forensics_service.parse_artifact(
            case_id=case_id,
            artifact_id=evidence_id,
            artifact_path=rec.vault_path,
            actor=user.user_id,
        )
        return run.model_dump(mode="json")

    @app.get("/cases/{case_id}/parse-runs/{parse_run_id}")
    def get_parse_run(
        case_id: str,
        parse_run_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        run = forensics_service.get_run(parse_run_id)
        if run is None or run.case_id != case_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="parse run not found")
        diags = forensics_service.get_diagnostics(parse_run_id)
        return {
            "run": run.model_dump(mode="json"),
            "diagnostics": [d.model_dump(mode="json") for d in diags],
        }

    @app.get("/cases/{case_id}/timeline")
    def query_timeline(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
        q: str | None = None,
        host: str | None = None,
        event_code: int | None = None,
        severity: str | None = None,
        cursor_ts_ns: int | None = None,
        cursor_event_uid: str | None = None,
        limit: int = 50,
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        page = timeline_store.query(
            case_id,
            q=q,
            host=host,
            event_code=event_code,
            severity=severity,
            cursor_ts_ns=cursor_ts_ns,
            cursor_event_uid=cursor_event_uid,
            limit=max(1, min(limit, 500)),
        )
        return {
            "items": [e.model_dump(mode="json") for e in page.items],
            "next_cursor": (
                {"ts_ns": page.next_cursor[0], "event_uid": page.next_cursor[1]}
                if page.next_cursor
                else None
            ),
            "clock_skew_unknown": page.clock_skew_unknown,
        }

    @app.get("/cases/{case_id}/events/{event_uid}/source")
    def inspect_event_source(
        case_id: str,
        event_uid: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        ev = timeline_store.get_event(case_id, event_uid)
        if ev is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
        rec = vault_store.get(ev.artifact_id)
        if rec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="artifact not found")
        return forensics_service.inspect_source(
            case_id=case_id,
            event_uid=event_uid,
            artifact_path=rec.vault_path,
        )

    @app.get("/cases/{case_id}/events/{event_uid}/links")
    def get_event_links(
        case_id: str,
        event_uid: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> list[dict[str, object]]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        return [lk.model_dump(mode="json") for lk in timeline_store.list_links(case_id, event_uid)]

    @app.post("/cases/{case_id}/ai/investigate")
    def ai_investigate(
        case_id: str,
        body: InvestigateRequest,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        run, findings = ai_service.investigate(
            case_id=case_id,
            question=body.question,
            actor=user.user_id,
            q=body.q,
            host=body.host,
            event_code=body.event_code,
            max_events=body.max_events,
        )
        return {
            "run": run.model_dump(mode="json"),
            "findings": [f.model_dump(mode="json") for f in findings],
        }

    @app.get("/cases/{case_id}/findings")
    def list_findings(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> list[dict[str, object]]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        return [f.model_dump(mode="json") for f in ai_service.list_findings(case_id)]

    @app.post("/cases/{case_id}/findings/{finding_id}/review")
    def review_finding(
        case_id: str,
        finding_id: str,
        body: ReviewFindingRequest,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        updated = ai_service.review_finding(
            case_id=case_id,
            finding_id=finding_id,
            decision=body.decision,
            actor=user.user_id,
        )
        if updated is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="finding not found")
        return updated.model_dump(mode="json")

    @app.post("/cases/{case_id}/reports/generate")
    def generate_report(
        case_id: str,
        body: ExportRequest,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        case = next(
            (c for c in case_store.list_for_user(user.user_id) if c.case_id == case_id),
            None,
        )
        if case is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="case not found")
        ev_list = list_evidence(case_id, user)
        custody_list = [
            {"action": e.action, "actor_id": e.actor_id}
            for e in custody_log.list_case(case_id)
        ]
        findings_list = [f.model_dump(mode="json") for f in ai_service.list_findings(case_id)]
        report = generate_case_report(
            case={"case_id": case.case_id, "title": case.title, "created_by": case.created_by},
            evidence_list=ev_list,
            custody_events=custody_list,
            findings=findings_list,
            selected_evidence_ids=body.selected_evidence_ids,
        )
        return report.model_dump(mode="json")

    @app.post("/cases/{case_id}/export")
    def export_package(
        case_id: str,
        body: ExportRequest,
        user: Annotated[User, Depends(get_current_user)],
    ) -> Response:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        case = next(
            (c for c in case_store.list_for_user(user.user_id) if c.case_id == case_id),
            None,
        )
        if case is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="case not found")
        ev_list = list_evidence(case_id, user)
        custody_list = [
            {"action": e.action, "actor_id": e.actor_id}
            for e in custody_log.list_case(case_id)
        ]
        findings_list = [f.model_dump(mode="json") for f in ai_service.list_findings(case_id)]
        zip_bytes = build_export_package(
            case={"case_id": case.case_id, "title": case.title, "created_by": case.created_by},
            evidence_list=ev_list,
            custody_events=custody_list,
            findings=findings_list,
            selected_evidence_ids=body.selected_evidence_ids,
        )
        custody_log.append(
            case_id=case_id,
            action="PACKAGE_EXPORTED",
            actor_id=user.user_id,
        )
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{case_id}-export.zip"'},
        )

    @app.post("/cases/{case_id}/compliance/bsa63-draft")
    def bsa63_draft(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        case = next(
            (c for c in case_store.list_for_user(user.user_id) if c.case_id == case_id),
            None,
        )
        if case is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="case not found")
        ev_list = list_evidence(case_id, user)
        custody_list = [
            {"action": e.action, "actor_id": e.actor_id}
            for e in custody_log.list_case(case_id)
        ]
        draft = generate_bsa_63_annex_draft(
            case={"case_id": case.case_id, "title": case.title, "created_by": case.created_by},
            evidence_list=ev_list,
            custody_events=custody_list,
        )
        return draft.model_dump(mode="json")

    @app.post("/cases/{case_id}/compliance/certin-draft")
    def certin_draft(
        case_id: str,
        user: Annotated[User, Depends(get_current_user)],
    ) -> dict[str, object]:
        if not case_store.is_member(case_id, user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="not a case member")
        case = next(
            (c for c in case_store.list_for_user(user.user_id) if c.case_id == case_id),
            None,
        )
        if case is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="case not found")
        findings_list = [f.model_dump(mode="json") for f in ai_service.list_findings(case_id)]
        draft = generate_certin_draft(
            case={"case_id": case.case_id, "title": case.title, "created_by": case.created_by},
            findings=findings_list,
        )
        return draft.model_dump(mode="json")

    return app


app = create_app()
