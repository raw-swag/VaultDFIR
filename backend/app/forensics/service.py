"""Forensic parsing orchestrator, provenance inspector, and parse-run custody."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.custody.service import CustodyLog
from app.forensics.evtx_parser import EvtxParser
from app.forensics.normalizers import WindowsEventNormalizer
from app.forensics.schema import (
    Diagnostic,
    NormalizedEvent,
    ParseContext,
    ParseRun,
    RawRecord,
    compute_record_tree_root,
)
from app.timeline.correlation import correlate_events
from app.timeline.service import TimelineStore


class ForensicsService:
    """Coordinates sandboxed parsing, normalization, correlation, and provenance inspection."""

    def __init__(self, timeline: TimelineStore, custody: CustodyLog) -> None:
        self._timeline = timeline
        self._custody = custody
        self._parser = EvtxParser()
        self._runs: dict[str, ParseRun] = {}
        self._diagnostics: dict[str, list[Diagnostic]] = {}

    def get_run(self, parse_run_id: str) -> ParseRun | None:
        return self._runs.get(parse_run_id)

    def get_diagnostics(self, parse_run_id: str) -> list[Diagnostic]:
        return list(self._diagnostics.get(parse_run_id, []))

    def parse_artifact(
        self,
        *,
        case_id: str,
        artifact_id: str,
        artifact_path: Path,
        actor: str,
        timeout_seconds: int = 30,
    ) -> ParseRun:
        parse_run_id = f"pr-{uuid.uuid4().hex[:12]}"
        ctx = ParseContext(
            case_id=case_id,
            artifact_id=artifact_id,
            parse_run_id=parse_run_id,
            timeout_seconds=timeout_seconds,
        )

        probe = self._parser.probe(artifact_path)
        if not probe.supported:
            diag = Diagnostic(
                code="UNSUPPORTED_ARTIFACT",
                severity="warning",
                message=probe.reason or "Unsupported artifact format",
            )
            run = ParseRun(
                parse_run_id=parse_run_id,
                case_id=case_id,
                artifact_id=artifact_id,
                parser_id=self._parser.parser_id,
                parser_version=self._parser.parser_version,
                upstream_version=self._parser.upstream_version,
                status="unsupported",
                diagnostic_count=1,
                completed_at=datetime.now(UTC),
            )
            self._runs[parse_run_id] = run
            self._diagnostics[parse_run_id] = [diag]
            self._custody.append(case_id, "PARSE_RUN_COMPLETED", actor, artifact_id)
            return run

        sandbox_res = self._parser.parse_sandboxed(artifact_path, ctx)
        normalizer = WindowsEventNormalizer(
            parser_id=self._parser.parser_id,
            parser_major=int(self._parser.parser_version.split(".")[0]),
        )

        events: list[NormalizedEvent] = []
        diags: list[Diagnostic] = list(sandbox_res.diagnostics)
        raw_hashes: list[str] = []

        for rec in sandbox_res.records:
            raw_hashes.append(rec.raw_record_sha256)
            norm_events, norm_diags = normalizer.normalize(rec, ctx)
            events.extend(norm_events)
            diags.extend(norm_diags)

        tree_root = compute_record_tree_root(raw_hashes)
        status = sandbox_res.status

        run = ParseRun(
            parse_run_id=parse_run_id,
            case_id=case_id,
            artifact_id=artifact_id,
            parser_id=self._parser.parser_id,
            parser_version=self._parser.parser_version,
            upstream_version=self._parser.upstream_version,
            status=status,  # type: ignore[arg-type]
            record_count=len(sandbox_res.records),
            event_count=len(events),
            diagnostic_count=len(diags),
            record_tree_root=tree_root,
            completed_at=datetime.now(UTC),
        )
        self._runs[parse_run_id] = run
        self._diagnostics[parse_run_id] = diags

        if events:
            self._timeline.add_events(case_id, events)
            all_case_events = self._timeline.list_case_events(case_id)
            links = correlate_events(case_id, all_case_events)
            self._timeline.set_links(case_id, links)

        action = "PARSE_RUN_FAILED" if status == "failed" else "PARSE_RUN_COMPLETED"
        self._custody.append(case_id, action, actor, artifact_id)
        return run

    def inspect_source(
        self,
        *,
        case_id: str,
        event_uid: str,
        artifact_path: Path,
    ) -> dict[str, Any]:
        """Re-parse the artifact and compare live raw_record_sha256 against stored event."""
        ev = self._timeline.get_event(case_id, event_uid)
        if ev is None:
            raise KeyError(f"Event {event_uid} not found")

        ctx = ParseContext(
            case_id=case_id,
            artifact_id=ev.artifact_id,
            parse_run_id=ev.parse_run_id,
        )
        sandbox_res = self._parser.parse_sandboxed(artifact_path, ctx)
        matched: RawRecord | None = None
        for rec in sandbox_res.records:
            if rec.record_id == ev.record_id and rec.record_index == ev.record_index:
                matched = rec
                break

        if matched is None:
            return {
                "event_uid": event_uid,
                "stored_raw_record_sha256": ev.raw_record_sha256,
                "live_raw_record_sha256": None,
                "verified": False,
                "reason": "record not found on re-parse",
            }

        return {
            "event_uid": event_uid,
            "stored_raw_record_sha256": ev.raw_record_sha256,
            "live_raw_record_sha256": matched.raw_record_sha256,
            "verified": matched.raw_record_sha256 == ev.raw_record_sha256,
            "raw_xml": matched.raw_xml,
            "data": matched.data,
        }
