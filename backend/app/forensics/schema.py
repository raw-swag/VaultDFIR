"""VDF-Event v1 schema, parser protocols, and deterministic provenance helpers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

EVENT_SCHEMA_VERSION = "vdf-event/1"


class ProbeResult(BaseModel):
    supported: bool
    parser_id: str
    format_name: str
    reason: str = ""


class RawRecord(BaseModel):
    record_id: int
    record_index: int
    timestamp_raw: str
    channel: str = ""
    provider: str = ""
    event_code: int = 0
    host: str = ""
    raw_xml: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    raw_record_sha256: str = ""


class Diagnostic(BaseModel):
    code: str
    severity: Literal["info", "warning", "error"]
    message: str
    record_id: int | None = None
    record_index: int | None = None


class NormalizedEvent(BaseModel):
    schema_version: str = EVENT_SCHEMA_VERSION
    event_uid: str
    case_id: str
    artifact_id: str
    parse_run_id: str
    ts_utc: datetime
    ts_ns: int
    ts_raw: str
    ts_source: str
    host: str = ""
    channel: str = ""
    provider: str = ""
    event_code: int = 0
    record_id: int = 0
    record_index: int = 0
    severity: Literal["info", "low", "medium", "high", "critical"] = "info"

    user_name: str | None = None
    user_sid: str | None = None
    logon_id: str | None = None
    process_guid: str | None = None
    process_id: int | None = None
    process_image: str | None = None
    parent_process_guid: str | None = None
    parent_image: str | None = None
    command_line: str | None = None
    file_path: str | None = None
    registry_key: str | None = None
    hashes: dict[str, str] = Field(default_factory=dict)
    src_ip: str | None = None
    src_port: int | None = None
    dst_ip: str | None = None
    dst_port: int | None = None
    protocol: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    raw_record_sha256: str


class ParseRun(BaseModel):
    parse_run_id: str
    case_id: str
    artifact_id: str
    parser_id: str
    parser_version: str
    upstream_version: str = ""
    status: Literal["running", "completed", "partial", "failed", "unsupported"]
    record_count: int = 0
    event_count: int = 0
    diagnostic_count: int = 0
    record_tree_root: str | None = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None


class EventLink(BaseModel):
    link_id: str
    case_id: str
    src_event_uid: str
    dst_event_uid: str
    link_type: str
    rule_id: str
    rule_version: str
    method: Literal["deterministic", "heuristic", "detection"]
    details: dict[str, Any] = Field(default_factory=dict)


@dataclass(frozen=True)
class ParseContext:
    case_id: str
    artifact_id: str
    parse_run_id: str
    ingest_time: datetime = field(default_factory=lambda: datetime.now(UTC))
    tz_assumption: str = "UTC"
    timeout_seconds: int = 30
    max_output_bytes: int = 64 * 1024 * 1024


class ArtifactParser(Protocol):
    parser_id: str
    parser_version: str
    upstream_version: str

    def probe(self, path: Path) -> ProbeResult: ...

    def parse(self, path: Path, ctx: ParseContext) -> Iterator[RawRecord | Diagnostic]: ...


class Normalizer(Protocol):
    def normalize(
        self, rec: RawRecord, ctx: ParseContext
    ) -> tuple[list[NormalizedEvent], list[Diagnostic]]: ...


def compute_raw_record_sha256(raw_xml: str, data: dict[str, Any]) -> str:
    """Compute canonical SHA-256 of a raw record (raw XML if present, else canonical JSON)."""
    payload = raw_xml.encode("utf-8") if raw_xml else json.dumps(
        data, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def compute_event_uid(
    *,
    case_id: str,
    artifact_id: str,
    parser_id: str,
    parser_major: int,
    record_id: int,
    record_index: int,
    sub_index: int = 0,
) -> str:
    """Deterministic event_uid so reprocessing reproduces identical IDs."""
    material = (
        f"{EVENT_SCHEMA_VERSION}|{case_id}|{artifact_id}|"
        f"{parser_id}|{parser_major}|{record_id}|{record_index}|{sub_index}"
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def compute_record_tree_root(raw_hashes: list[str]) -> str | None:
    """Compute a deterministic Merkle-like SHA-256 root over ordered raw_record_sha256 hashes."""
    if not raw_hashes:
        return None
    layer = [bytes.fromhex(h) for h in raw_hashes]
    while len(layer) > 1:
        next_layer: list[bytes] = []
        for i in range(0, len(layer), 2):
            left = layer[i]
            right = layer[i + 1] if i + 1 < len(layer) else left
            next_layer.append(hashlib.sha256(b"\x01" + left + right).digest())
        layer = next_layer
    return layer[0].hex()
