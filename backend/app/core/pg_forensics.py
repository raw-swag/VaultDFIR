"""PostgreSQL-backed Timeline, Forensics, and AI services."""

from __future__ import annotations

import json
from pathlib import Path

import psycopg

from app.ai.schema import AIRun, LLMProvider, StoredFinding
from app.ai.service import AIService
from app.custody.service import CustodyLog
from app.forensics.schema import Diagnostic, EventLink, NormalizedEvent, ParseRun
from app.forensics.service import ForensicsService
from app.timeline.service import TimelineStore


class PgTimelineStore(TimelineStore):
    """TimelineStore backed by PostgreSQL `events` and `event_links` tables."""

    def __init__(self, dsn: str) -> None:
        super().__init__()
        self._dsn = dsn
        self._load_from_db()

    def _load_from_db(self) -> None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT event_uid, case_id, artifact_id, parse_run_id, ts_utc, ts_ns,
                       ts_raw, ts_source, host, channel, provider, event_code,
                       record_id, record_index, severity, user_name, user_sid,
                       logon_id, process_guid, process_id, process_image,
                       parent_process_guid, parent_image, command_line,
                       file_path, registry_key, hashes, src_ip, src_port,
                       dst_ip, dst_port, protocol, fields, raw_record_sha256
                FROM events ORDER BY ts_ns ASC, event_uid ASC
                """
            )
            for r in cur.fetchall():
                ev = NormalizedEvent(
                    event_uid=r[0],
                    case_id=r[1],
                    artifact_id=r[2],
                    parse_run_id=r[3],
                    ts_utc=r[4],
                    ts_ns=int(r[5]),
                    ts_raw=r[6],
                    ts_source=r[7],
                    host=r[8],
                    channel=r[9],
                    provider=r[10],
                    event_code=int(r[11]),
                    record_id=int(r[12]),
                    record_index=int(r[13]),
                    severity=r[14],
                    user_name=r[15],
                    user_sid=r[16],
                    logon_id=r[17],
                    process_guid=r[18],
                    process_id=r[19],
                    process_image=r[20],
                    parent_process_guid=r[21],
                    parent_image=r[22],
                    command_line=r[23],
                    file_path=r[24],
                    registry_key=r[25],
                    hashes=dict(r[26] or {}),
                    src_ip=r[27],
                    src_port=r[28],
                    dst_ip=r[29],
                    dst_port=r[30],
                    protocol=r[31],
                    fields=dict(r[32] or {}),
                    raw_record_sha256=r[33],
                )
                super().add_events(ev.case_id, [ev])

            cur.execute(
                """
                SELECT link_id, case_id, src_event_uid, dst_event_uid,
                       link_type, rule_id, rule_version, method, details
                FROM event_links
                """
            )
            for r in cur.fetchall():
                lnk = EventLink(
                    link_id=r[0],
                    case_id=r[1],
                    src_event_uid=r[2],
                    dst_event_uid=r[3],
                    link_type=r[4],
                    rule_id=r[5],
                    rule_version=r[6],
                    method=r[7],
                    details=dict(r[8] or {}),
                )
                self.set_links(lnk.case_id, [*self.list_links(lnk.case_id), lnk])

    def add_events(self, case_id: str, events: list[NormalizedEvent]) -> None:
        super().add_events(case_id, events)
        if not events:
            return
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            for ev in events:
                cur.execute(
                    """
                    INSERT INTO events (
                        event_uid, case_id, artifact_id, parse_run_id, ts_utc, ts_ns,
                        ts_raw, ts_source, host, channel, provider, event_code,
                        record_id, record_index, severity, user_name, user_sid,
                        logon_id, process_guid, process_id, process_image,
                        parent_process_guid, parent_image, command_line,
                        file_path, registry_key, hashes, src_ip, src_port,
                        dst_ip, dst_port, protocol, fields, raw_record_sha256
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    ) ON CONFLICT (event_uid) DO NOTHING
                    """,
                    (
                        ev.event_uid,
                        ev.case_id,
                        ev.artifact_id,
                        ev.parse_run_id,
                        ev.ts_utc,
                        ev.ts_ns,
                        ev.ts_raw,
                        ev.ts_source,
                        ev.host,
                        ev.channel,
                        ev.provider,
                        ev.event_code,
                        ev.record_id,
                        ev.record_index,
                        ev.severity,
                        ev.user_name,
                        ev.user_sid,
                        ev.logon_id,
                        ev.process_guid,
                        ev.process_id,
                        ev.process_image,
                        ev.parent_process_guid,
                        ev.parent_image,
                        ev.command_line,
                        ev.file_path,
                        ev.registry_key,
                        json.dumps(ev.hashes),
                        ev.src_ip,
                        ev.src_port,
                        ev.dst_ip,
                        ev.dst_port,
                        ev.protocol,
                        json.dumps(ev.fields),
                        ev.raw_record_sha256,
                    ),
                )
            conn.commit()

    def set_links(self, case_id: str, links: list[EventLink]) -> None:
        super().set_links(case_id, links)
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM event_links WHERE case_id = %s", (case_id,))
            for lnk in links:
                cur.execute(
                    """
                    INSERT INTO event_links
                        (link_id, case_id, src_event_uid, dst_event_uid,
                         link_type, rule_id, rule_version, method, details)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (link_id) DO NOTHING
                    """,
                    (
                        lnk.link_id,
                        lnk.case_id,
                        lnk.src_event_uid,
                        lnk.dst_event_uid,
                        lnk.link_type,
                        lnk.rule_id,
                        lnk.rule_version,
                        lnk.method,
                        json.dumps(lnk.details),
                    ),
                )
            conn.commit()


class PgForensicsService(ForensicsService):
    """ForensicsService backed by PostgreSQL `parse_runs` and `parse_diagnostics`."""

    def __init__(self, timeline: TimelineStore, custody: CustodyLog, dsn: str) -> None:
        super().__init__(timeline, custody)
        self._dsn = dsn
        self._load_from_db()

    def _load_from_db(self) -> None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT parse_run_id, case_id, artifact_id, parser_id, parser_version,
                       upstream_version, status, record_count, event_count,
                       diagnostic_count, record_tree_root, started_at, completed_at
                FROM parse_runs
                """
            )
            for r in cur.fetchall():
                run = ParseRun(
                    parse_run_id=r[0],
                    case_id=r[1],
                    artifact_id=r[2],
                    parser_id=r[3],
                    parser_version=r[4],
                    upstream_version=r[5],
                    status=r[6],
                    record_count=int(r[7]),
                    event_count=int(r[8]),
                    diagnostic_count=int(r[9]),
                    record_tree_root=r[10],
                    started_at=r[11],
                    completed_at=r[12],
                )
                self._runs[run.parse_run_id] = run

            cur.execute(
                """
                SELECT parse_run_id, code, severity, message, record_id, record_index
                FROM parse_diagnostics
                """
            )
            for r in cur.fetchall():
                diag = Diagnostic(
                    code=r[1],
                    severity=r[2],
                    message=r[3],
                    record_id=r[4],
                    record_index=r[5],
                )
                self._diagnostics.setdefault(r[0], []).append(diag)

    def parse_artifact(
        self,
        *,
        case_id: str,
        artifact_id: str,
        artifact_path: Path,
        actor: str,
        timeout_seconds: int = 30,
    ) -> ParseRun:
        real_timeline = self._timeline
        temp_timeline = TimelineStore()
        self._timeline = temp_timeline
        try:
            run = super().parse_artifact(
                case_id=case_id,
                artifact_id=artifact_id,
                artifact_path=artifact_path,
                actor=actor,
                timeout_seconds=timeout_seconds,
            )
        finally:
            self._timeline = real_timeline

        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO parse_runs (
                    parse_run_id, case_id, artifact_id, parser_id, parser_version,
                    upstream_version, status, record_count, event_count,
                    diagnostic_count, record_tree_root, started_at, completed_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (parse_run_id) DO NOTHING
                """,
                (
                    run.parse_run_id,
                    run.case_id,
                    run.artifact_id,
                    run.parser_id,
                    run.parser_version,
                    run.upstream_version,
                    run.status,
                    run.record_count,
                    run.event_count,
                    run.diagnostic_count,
                    run.record_tree_root,
                    run.started_at,
                    run.completed_at,
                ),
            )
            for idx, diag in enumerate(self._diagnostics.get(run.parse_run_id, [])):
                cur.execute(
                    """
                    INSERT INTO parse_diagnostics
                        (diagnostic_id, parse_run_id, case_id, artifact_id, code, severity,
                         message, record_id, record_index)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (diagnostic_id) DO NOTHING
                    """,
                    (
                        f"diag-{run.parse_run_id}-{idx}",
                        run.parse_run_id,
                        run.case_id,
                        run.artifact_id,
                        diag.code,
                        diag.severity,
                        diag.message,
                        diag.record_id,
                        diag.record_index,
                    ),
                )
            conn.commit()

        events = temp_timeline.list_case_events(case_id)
        if events:
            real_timeline.add_events(case_id, events)
        links = temp_timeline.list_links(case_id)
        if links:
            real_timeline.set_links(case_id, links)
        return run


class PgAIService(AIService):
    """AIService backed by PostgreSQL `ai_runs` and `findings` tables."""

    def __init__(
        self,
        timeline: TimelineStore,
        custody: CustodyLog,
        dsn: str,
        provider: LLMProvider | None = None,
    ) -> None:
        super().__init__(timeline, custody, provider=provider)
        self._dsn = dsn
        self._load_from_db()

    def _load_from_db(self) -> None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT ai_run_id, case_id, question, retrieval_spec, event_uids,
                       input_sha256, model_name, model_digest, prompt_version,
                       runtime, external, status, raw_output, validator_report, created_at
                FROM ai_runs
                """
            )
            for r in cur.fetchall():
                run = AIRun(
                    ai_run_id=r[0],
                    case_id=r[1],
                    question=r[2],
                    retrieval_spec=dict(r[3] or {}),
                    event_uids=list(r[4] or []),
                    input_sha256=r[5],
                    model_name=r[6],
                    model_digest=r[7],
                    prompt_version=r[8],
                    runtime=r[9],
                    external=bool(r[10]),
                    status=r[11],
                    raw_output=r[12],
                    validator_report=dict(r[13] or {}),
                    created_at=r[14],
                )
                self._runs[run.ai_run_id] = run

            cur.execute(
                """
                SELECT f.finding_id, f.ai_run_id, f.case_id, f.finding_ref, f.kind, f.title,
                       f.description, f.supporting, f.timestamps, f.source_artifact_ids,
                       f.evidence_strength, f.uncertainty, f.missing_evidence,
                       f.analysis_method, f.status, f.reviewed_by, f.reviewed_at, f.created_at,
                       a.model_name, a.model_digest, a.prompt_version, a.runtime
                FROM findings f
                JOIN ai_runs a ON f.ai_run_id = a.ai_run_id
                ORDER BY f.created_at ASC
                """
            )
            for r in cur.fetchall():
                f = StoredFinding(
                    finding_id=r[0],
                    ai_run_id=r[1],
                    case_id=r[2],
                    finding_ref=r[3],
                    kind=r[4],
                    title=r[5],
                    description=r[6],
                    supporting=list(r[7] or []),
                    timestamps=list(r[8] or []),
                    source_artifact_ids=list(r[9] or []),
                    evidence_strength=r[10],
                    uncertainty=r[11],
                    missing_evidence=list(r[12] or []),
                    analysis_method=r[13],
                    status=r[14],
                    reviewed_by=r[15],
                    reviewed_at=r[16],
                    created_at=r[17],
                    model_name=r[18],
                    model_digest=r[19],
                    prompt_version=r[20],
                    runtime=r[21],
                )
                self._findings[f.finding_id] = f

    def investigate(
        self,
        *,
        case_id: str,
        question: str,
        actor: str,
        q: str | None = None,
        host: str | None = None,
        event_code: int | None = None,
        max_events: int = 30,
    ) -> tuple[AIRun, list[StoredFinding]]:
        run, created = super().investigate(
            case_id=case_id,
            question=question,
            actor=actor,
            q=q,
            host=host,
            event_code=event_code,
            max_events=max_events,
        )
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ai_runs (
                    ai_run_id, case_id, question, input_sha256, model_name,
                    model_digest, prompt_version, runtime, external, status,
                    raw_output, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ai_run_id) DO NOTHING
                """,
                (
                    run.ai_run_id,
                    run.case_id,
                    run.question,
                    run.input_sha256,
                    run.model_name,
                    run.model_digest,
                    run.prompt_version,
                    run.runtime,
                    run.external,
                    run.status,
                    run.raw_output or "",
                    run.created_at,
                ),
            )
            for f in created:
                cur.execute(
                    """
                    INSERT INTO findings (
                        finding_id, ai_run_id, case_id, finding_ref, kind, title,
                        description, supporting, timestamps, source_artifact_ids,
                        evidence_strength, uncertainty, missing_evidence,
                        analysis_method, status, reviewed_by, reviewed_at, created_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s
                    ) ON CONFLICT (finding_id) DO NOTHING
                    """,
                    (
                        f.finding_id,
                        f.ai_run_id,
                        f.case_id,
                        f.finding_ref,
                        f.kind,
                        f.title,
                        f.description,
                        json.dumps([s.model_dump(mode="json") for s in f.supporting]),
                        json.dumps(f.timestamps),
                        json.dumps(f.source_artifact_ids),
                        f.evidence_strength,
                        f.uncertainty,
                        json.dumps(f.missing_evidence),
                        f.analysis_method,
                        f.status,
                        f.reviewed_by,
                        f.reviewed_at,
                        f.created_at,
                    ),
                )
            conn.commit()
        return run, created

    def review_finding(
        self,
        *,
        case_id: str,
        finding_id: str,
        decision: str,
        actor: str,
    ) -> StoredFinding | None:
        updated = super().review_finding(
            case_id=case_id,
            finding_id=finding_id,
            decision=decision,  # type: ignore[arg-type]
            actor=actor,
        )
        if updated is not None:
            with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE findings
                    SET status = %s, reviewed_by = %s, reviewed_at = %s
                    WHERE finding_id = %s AND case_id = %s
                    """,
                    (
                        updated.status,
                        updated.reviewed_by,
                        updated.reviewed_at,
                        updated.finding_id,
                        updated.case_id,
                    ),
                )
                conn.commit()
        return updated
