"""AI investigation service: retrieval, LLM + repair loop, validation, and custody."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from app.ai.provider import OllamaProvider
from app.ai.retrieval import build_retrieval_bundle
from app.ai.schema import PROMPT_VERSION, AIRun, LLMProvider, StoredFinding
from app.ai.validator import validate_finding_set
from app.custody.service import CustodyLog
from app.timeline.service import TimelineStore

_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / PROMPT_VERSION / "system.md"


class AIService:
    """Coordinates deterministic retrieval, local LLM inference, validation, and review."""

    def __init__(
        self,
        timeline: TimelineStore,
        custody: CustodyLog,
        provider: LLMProvider | None = None,
    ) -> None:
        self._timeline = timeline
        self._custody = custody
        self._provider: LLMProvider = provider or OllamaProvider()
        self._runs: dict[str, AIRun] = {}
        self._findings: dict[str, StoredFinding] = {}

    def set_provider(self, provider: LLMProvider) -> None:
        self._provider = provider

    def get_run(self, ai_run_id: str) -> AIRun | None:
        return self._runs.get(ai_run_id)

    def list_findings(self, case_id: str) -> list[StoredFinding]:
        return [f for f in self._findings.values() if f.case_id == case_id]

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
        ai_run_id = f"air-{uuid.uuid4().hex[:12]}"
        bundle = build_retrieval_bundle(
            self._timeline,
            case_id,
            q=q,
            host=host,
            event_code=event_code,
            max_events=max_events,
        )
        retrieval_spec = {"q": q, "host": host, "event_code": event_code, "max_events": max_events}
        event_uids = [e.event_uid for e in bundle.events]

        if not bundle.events:
            run = AIRun(
                ai_run_id=ai_run_id,
                case_id=case_id,
                question=question,
                retrieval_spec=retrieval_spec,
                event_uids=event_uids,
                input_sha256=bundle.input_sha256,
                model_name=self._provider.model_name,
                model_digest=self._provider.model_digest,
                prompt_version=PROMPT_VERSION,
                runtime=self._provider.runtime,
                status="abstained",
                validator_report={"reason": "no matching events in parsed artifacts"},
            )
            self._runs[ai_run_id] = run
            return run, []

        system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")
        user_prompt = f"Question: {question}\n\nEvidence:\n{bundle.context_text}"
        case_links = self._timeline.list_links(case_id)

        raw_output = self._provider.generate_json(
            system_prompt=system_prompt, user_prompt=user_prompt
        )
        val = validate_finding_set(raw_output, bundle.alias_map, case_links)

        # Single repair attempt if validation fails
        if not val.valid:
            repair_prompt = (
                f"{user_prompt}\n\nYour previous JSON output failed validation with errors:\n"
                + "\n".join(val.errors)
                + "\nFix these errors and output valid JSON."
            )
            raw_output = self._provider.generate_json(
                system_prompt=system_prompt, user_prompt=repair_prompt
            )
            val = validate_finding_set(raw_output, bundle.alias_map, case_links)

        if not val.valid or val.parsed is None:
            run = AIRun(
                ai_run_id=ai_run_id,
                case_id=case_id,
                question=question,
                retrieval_spec=retrieval_spec,
                event_uids=event_uids,
                input_sha256=bundle.input_sha256,
                model_name=self._provider.model_name,
                model_digest=self._provider.model_digest,
                prompt_version=PROMPT_VERSION,
                runtime=self._provider.runtime,
                status="rejected",
                raw_output=raw_output,
                validator_report={"valid": False, "errors": val.errors},
            )
            self._runs[ai_run_id] = run
            return run, []

        if val.parsed.outcome == "abstain":
            run = AIRun(
                ai_run_id=ai_run_id,
                case_id=case_id,
                question=question,
                retrieval_spec=retrieval_spec,
                event_uids=event_uids,
                input_sha256=bundle.input_sha256,
                model_name=self._provider.model_name,
                model_digest=self._provider.model_digest,
                prompt_version=PROMPT_VERSION,
                runtime=self._provider.runtime,
                status="abstained",
                raw_output=raw_output,
                validator_report={"valid": True, "abstain_reason": val.parsed.abstain_reason},
            )
            self._runs[ai_run_id] = run
            return run, []

        stored: list[StoredFinding] = []
        for rf in val.parsed.findings:
            artifact_ids = sorted(
                {
                    bundle.alias_map[c.evidence].artifact_id
                    for c in rf.supporting
                    if c.evidence in bundle.alias_map
                }
            )
            sf = StoredFinding(
                finding_id=f"fnd-{uuid.uuid4().hex[:12]}",
                ai_run_id=ai_run_id,
                case_id=case_id,
                finding_ref=rf.finding_ref,
                kind=rf.kind,
                title=rf.title,
                description=rf.description,
                supporting=rf.supporting,
                timestamps=rf.timestamps,
                source_artifact_ids=artifact_ids,
                evidence_strength=rf.evidence_strength,
                uncertainty=rf.uncertainty,
                missing_evidence=rf.missing_evidence,
                model_name=self._provider.model_name,
                model_digest=self._provider.model_digest,
                prompt_version=PROMPT_VERSION,
                runtime=self._provider.runtime,
            )
            self._findings[sf.finding_id] = sf
            stored.append(sf)
            self._custody.append(case_id, "FINDING_PROPOSED", actor, sf.finding_id)

        run = AIRun(
            ai_run_id=ai_run_id,
            case_id=case_id,
            question=question,
            retrieval_spec=retrieval_spec,
            event_uids=event_uids,
            input_sha256=bundle.input_sha256,
            model_name=self._provider.model_name,
            model_digest=self._provider.model_digest,
            prompt_version=PROMPT_VERSION,
            runtime=self._provider.runtime,
            status="completed",
            raw_output=raw_output,
            validator_report={"valid": True, "finding_count": len(stored)},
        )
        self._runs[ai_run_id] = run
        return run, stored

    def review_finding(
        self,
        *,
        case_id: str,
        finding_id: str,
        decision: Literal["verified", "rejected"],
        actor: str,
    ) -> StoredFinding | None:
        sf = self._findings.get(finding_id)
        if sf is None or sf.case_id != case_id:
            return None
        updated = sf.model_copy(
            update={
                "status": decision,
                "reviewed_by": actor,
                "reviewed_at": datetime.now(UTC),
            }
        )
        self._findings[finding_id] = updated
        self._custody.append(case_id, "FINDING_REVIEWED", actor, finding_id)
        return updated
