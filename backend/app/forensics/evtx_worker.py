"""Subprocess worker for EvtxParser. Reads artifact read-only and emits JSONL."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from app.forensics.schema import Diagnostic, RawRecord, compute_raw_record_sha256

EVTX_MAGIC = b"ElfFile\x00"
LAB_EVTX_MAGIC = b"# VDF-EVTX-JSONL/1"


def _emit(kind: str, payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps({"kind": kind, "payload": payload}) + "\n")


def _parse_lab_jsonl(path: Path) -> int:
    had_error = False
    with path.open("rb") as fh:
        lines = fh.read().splitlines()

    idx = 0
    for line_no, raw_line in enumerate(lines[1:], start=2):
        if not raw_line.strip():
            continue
        try:
            obj = json.loads(raw_line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            _emit(
                "diagnostic",
                Diagnostic(
                    code="CORRUPT_RECORD",
                    severity="error",
                    message=f"Malformed lab EVTX record at line {line_no}: {exc}",
                    record_index=idx,
                ).model_dump(),
            )
            had_error = True
            idx += 1
            continue

        raw_xml = str(obj.get("raw_xml", ""))
        data = dict(obj.get("data", {}))
        rec = RawRecord(
            record_id=int(obj.get("record_id", idx + 1)),
            record_index=idx,
            timestamp_raw=str(obj.get("timestamp_raw", "")),
            channel=str(obj.get("channel", "")),
            provider=str(obj.get("provider", "")),
            event_code=int(obj.get("event_code", 0)),
            host=str(obj.get("host", "")),
            raw_xml=raw_xml,
            data=data,
            raw_record_sha256=compute_raw_record_sha256(raw_xml, data),
        )
        _emit("record", rec.model_dump())
        idx += 1

    return 1 if had_error else 0


def _parse_binary_evtx(path: Path) -> int:
    try:
        from evtx import PyEvtxParser  # type: ignore[import-not-found]
    except ImportError:
        _emit(
            "diagnostic",
            Diagnostic(
                code="EVTX_LIB_MISSING",
                severity="error",
                message="pyevtx-rs ('evtx') package is not installed in worker environment",
            ).model_dump(),
        )
        return 1

    had_error = False
    parser = PyEvtxParser(str(path))
    for idx, rec in enumerate(parser.records_json()):
        try:
            data = json.loads(rec["data"])
            system = data.get("Event", {}).get("System", {})
            event_id_raw = system.get("EventID", 0)
            event_code = (
                int(event_id_raw.get("#text", 0))
                if isinstance(event_id_raw, dict)
                else int(event_id_raw or 0)
            )
            ts_raw = str(system.get("TimeCreated", {}).get("#attributes", {}).get("SystemTime", ""))
            raw_xml = ""
            raw_rec = RawRecord(
                record_id=int(rec.get("event_record_id", idx + 1)),
                record_index=idx,
                timestamp_raw=ts_raw,
                channel=str(system.get("Channel", "")),
                provider=str(system.get("Provider", {}).get("#attributes", {}).get("Name", "")),
                event_code=event_code,
                host=str(system.get("Computer", "")),
                raw_xml=raw_xml,
                data=data,
                raw_record_sha256=compute_raw_record_sha256(raw_xml, data),
            )
            _emit("record", raw_rec.model_dump())
        except Exception as exc:  # noqa: BLE001
            _emit(
                "diagnostic",
                Diagnostic(
                    code="CORRUPT_RECORD",
                    severity="error",
                    message=f"Failed to decode EVTX record {idx}: {exc}",
                    record_index=idx,
                ).model_dump(),
            )
            had_error = True
    return 1 if had_error else 0


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("usage: python -m app.forensics.evtx_worker <artifact_path>\n")
        return 2
    path = Path(sys.argv[1])
    with path.open("rb") as fh:
        header = fh.read(32)
    if header.startswith(LAB_EVTX_MAGIC):
        return _parse_lab_jsonl(path)
    if header.startswith(EVTX_MAGIC):
        return _parse_binary_evtx(path)
    _emit(
        "diagnostic",
        Diagnostic(
            code="UNSUPPORTED_FORMAT",
            severity="error",
            message="Unsupported file magic bytes",
        ).model_dump(),
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
