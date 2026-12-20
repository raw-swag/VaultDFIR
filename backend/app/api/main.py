"""FastAPI application for VaultDFIR Phase 2."""

import base64
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel

from app.auth.service import AuthStore, User
from app.cases.service import CaseStore
from app.core.config import Settings
from app.custody.service import CustodyLog
from app.evidence.vault import VaultStore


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


def create_app(vault_root: Path | None = None) -> FastAPI:
    settings = Settings.from_env()
    root = vault_root or settings.vault_root

    auth_store = AuthStore()
    case_store = CaseStore()
    vault_store = VaultStore(root)
    custody_log = CustodyLog()

    app = FastAPI(title="VaultDFIR API", version="0.2.0")
    app.state.auth_store = auth_store
    app.state.case_store = case_store
    app.state.vault_store = vault_store
    app.state.custody_log = custody_log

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

    return app
