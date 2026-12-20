"""Phase 4 AI schemas: vdf-finding-set/1, ai_runs, findings, and LLMProvider protocol."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

FINDING_SET_SCHEMA_VERSION = "vdf-finding-set/1"
PROMPT_VERSION = "v1"


class SupportingCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence: str
    role: Literal["supports", "context", "contradicts"]
    quoted_fields: dict[str, str] = Field(default_factory=dict)


class RawFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_ref: str
    kind: Literal["observation", "hypothesis", "gap"]
    title: str = Field(max_length=120)
    description: str
    supporting: list[SupportingCitation] = Field(default_factory=list)
    timestamps: list[str] = Field(default_factory=list)
    evidence_strength: Literal["direct", "corroborated", "inference", "insufficient"]
    uncertainty: str = ""
    missing_evidence: list[str] = Field(default_factory=list)


class FindingSetOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["vdf-finding-set/1"]
    outcome: Literal["findings", "abstain"]
    abstain_reason: str = ""
    findings: list[RawFinding] = Field(default_factory=list)


class StoredFinding(BaseModel):
    finding_id: str
    ai_run_id: str
    case_id: str
    finding_ref: str
    kind: Literal["observation", "hypothesis", "gap"]
    title: str
    description: str
    supporting: list[SupportingCitation]
    timestamps: list[str]
    source_artifact_ids: list[str]
    evidence_strength: Literal["direct", "corroborated", "inference", "insufficient"]
    uncertainty: str
    missing_evidence: list[str]
    analysis_method: str = "retrieval+llm"
    model_name: str
    model_digest: str
    prompt_version: str
    runtime: str
    status: Literal["proposed", "verified", "rejected"] = "proposed"
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AIRun(BaseModel):
    ai_run_id: str
    case_id: str
    question: str
    retrieval_spec: dict[str, Any]
    event_uids: list[str]
    input_sha256: str
    model_name: str
    model_digest: str
    prompt_version: str
    runtime: str
    external: bool = False
    status: Literal["completed", "abstained", "rejected", "error"]
    raw_output: str = ""
    validator_report: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LLMProvider(Protocol):
    model_name: str
    model_digest: str
    runtime: str

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        seed: int = 42,
    ) -> str: ...
