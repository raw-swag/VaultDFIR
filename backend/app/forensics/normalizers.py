"""Sysmon, Security, System, and PowerShell normalizers -> VDF-Event v1."""

from __future__ import annotations

from typing import Any, Literal

from app.forensics.schema import (
    Diagnostic,
    NormalizedEvent,
    ParseContext,
    RawRecord,
    compute_event_uid,
    compute_raw_record_sha256,
)
from app.forensics.timestamps import check_timestamp_anomalies, parse_utc_timestamp

_SYSMON_CHANNEL = "Microsoft-Windows-Sysmon/Operational"
_SECURITY_CHANNEL = "Security"
_SYSTEM_CHANNEL = "System"
_POWERSHELL_CHANNEL = "Microsoft-Windows-PowerShell/Operational"

_SYSMON_KNOWN_IDS = {1, 3, 5, 7, 8, 10, 11, 12, 13, 14, 22}


def _parse_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    if isinstance(val, int):
        return val
    s = str(val).strip()
    if s.startswith("0x"):
        return int(s, 16)
    return int(s)


def _parse_hashes(raw_hashes: str | None) -> dict[str, str]:
    if not raw_hashes:
        return {}
    out: dict[str, str] = {}
    for part in raw_hashes.split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().lower()] = v.strip().lower()
    return out


def _extract_event_data(rec: RawRecord) -> dict[str, Any]:
    event_obj = rec.data.get("Event", {})
    if isinstance(event_obj, dict) and "EventData" in event_obj:
        ed = event_obj["EventData"]
        if isinstance(ed, dict):
            return dict(ed)
    return dict(rec.data)


class WindowsEventNormalizer:
    """Normalizes Sysmon, Security, System, and PowerShell records to VDF-Event v1."""

    def __init__(self, parser_id: str = "evtx.windows", parser_major: int = 1) -> None:
        self.parser_id = parser_id
        self.parser_major = parser_major
        self._prev_record_id: int | None = None

    def normalize(
        self, rec: RawRecord, ctx: ParseContext
    ) -> tuple[list[NormalizedEvent], list[Diagnostic]]:
        ed = _extract_event_data(rec)
        ts_utc, ts_ns = parse_utc_timestamp(rec.timestamp_raw)

        sysmon_utc = ed.get("UtcTime") if rec.channel == _SYSMON_CHANNEL else None
        diags = check_timestamp_anomalies(
            ts_utc=ts_utc,
            ingest_time=ctx.ingest_time,
            record_id=rec.record_id,
            record_index=rec.record_index,
            prev_record_id=self._prev_record_id,
            sysmon_utc_time=str(sysmon_utc) if sysmon_utc else None,
        )
        self._prev_record_id = rec.record_id

        raw_sha = rec.raw_record_sha256 or compute_raw_record_sha256(rec.raw_xml, rec.data)
        event_uid = compute_event_uid(
            case_id=ctx.case_id,
            artifact_id=ctx.artifact_id,
            parser_id=self.parser_id,
            parser_major=self.parser_major,
            record_id=rec.record_id,
            record_index=rec.record_index,
            sub_index=0,
        )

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
        hashes: dict[str, str] = {}
        src_ip: str | None = None
        src_port: int | None = None
        dst_ip: str | None = None
        dst_port: int | None = None
        protocol: str | None = None

        if rec.channel == _SYSMON_CHANNEL:
            user_name = ed.get("User")
            process_guid = ed.get("ProcessGuid") or ed.get("SourceProcessGuid")
            process_id = _parse_int(ed.get("ProcessId") or ed.get("SourceProcessId"))
            process_image = ed.get("Image") or ed.get("SourceImage")
            if rec.event_code == 1:
                parent_process_guid = ed.get("ParentProcessGuid")
                parent_image = ed.get("ParentImage")
                command_line = ed.get("CommandLine")
                logon_id = ed.get("LogonId")
                hashes = _parse_hashes(ed.get("Hashes"))
            elif rec.event_code == 3:
                src_ip = ed.get("SourceIp")
                src_port = _parse_int(ed.get("SourcePort"))
                dst_ip = ed.get("DestinationIp")
                dst_port = _parse_int(ed.get("DestinationPort"))
                protocol = ed.get("Protocol")
            elif rec.event_code in (7, 11):
                file_path = ed.get("TargetFilename") or ed.get("ImageLoaded")
                hashes = _parse_hashes(ed.get("Hashes"))
            elif rec.event_code in (12, 13, 14):
                registry_key = ed.get("TargetObject")
            elif rec.event_code == 22:
                fields_query = ed.get("QueryName")
                if fields_query:
                    ed["query_name"] = fields_query
            elif rec.event_code not in _SYSMON_KNOWN_IDS:
                diags.append(
                    Diagnostic(
                        code="SYSMON_UNKNOWN_EVENT_ID",
                        severity="info",
                        message=(
                            f"Retained unknown Sysmon event ID {rec.event_code} as generic event"
                        ),
                        record_id=rec.record_id,
                        record_index=rec.record_index,
                    )
                )

        elif rec.channel == _SECURITY_CHANNEL:
            user_name = ed.get("TargetUserName") or ed.get("SubjectUserName")
            user_sid = ed.get("TargetUserSid") or ed.get("SubjectUserSid")
            logon_id = ed.get("TargetLogonId") or ed.get("SubjectLogonId")
            if rec.event_code == 4688:
                process_id = _parse_int(ed.get("NewProcessId"))
                process_image = ed.get("NewProcessName")
                parent_image = ed.get("ParentProcessName")
                command_line = ed.get("CommandLine")
            elif rec.event_code == 4625:
                severity = "medium"
                src_ip = ed.get("IpAddress")
                src_port = _parse_int(ed.get("IpPort"))
            elif rec.event_code == 4624:
                src_ip = ed.get("IpAddress")
                src_port = _parse_int(ed.get("IpPort"))
            elif rec.event_code == 1102:
                severity = "high"
                diags.append(
                    Diagnostic(
                        code="LOG_CLEARED_EVENT",
                        severity="warning",
                        message="Security audit log cleared (Event ID 1102)",
                        record_id=rec.record_id,
                        record_index=rec.record_index,
                    )
                )

        elif rec.channel == _SYSTEM_CHANNEL:
            if rec.event_code == 7045:
                severity = "medium"
                file_path = ed.get("ImagePath")
            elif rec.event_code == 104:
                severity = "high"
                diags.append(
                    Diagnostic(
                        code="LOG_CLEARED_EVENT",
                        severity="warning",
                        message="System event log cleared (Event ID 104)",
                        record_id=rec.record_id,
                        record_index=rec.record_index,
                    )
                )

        elif rec.channel == _POWERSHELL_CHANNEL and rec.event_code == 4104:
            command_line = ed.get("ScriptBlockText")
            file_path = ed.get("Path")
            user_sid = ed.get("UserId")

        ev = NormalizedEvent(
            event_uid=event_uid,
            case_id=ctx.case_id,
            artifact_id=ctx.artifact_id,
            parse_run_id=ctx.parse_run_id,
            ts_utc=ts_utc,
            ts_ns=ts_ns,
            ts_raw=rec.timestamp_raw,
            ts_source="System/TimeCreated",
            host=rec.host,
            channel=rec.channel,
            provider=rec.provider,
            event_code=rec.event_code,
            record_id=rec.record_id,
            record_index=rec.record_index,
            severity=severity,
            user_name=user_name,
            user_sid=user_sid,
            logon_id=logon_id,
            process_guid=process_guid,
            process_id=process_id,
            process_image=process_image,
            parent_process_guid=parent_process_guid,
            parent_image=parent_image,
            command_line=command_line,
            file_path=file_path,
            registry_key=registry_key,
            hashes=hashes,
            src_ip=src_ip,
            src_port=src_port,
            dst_ip=dst_ip,
            dst_port=dst_port,
            protocol=protocol,
            fields=ed,
            raw_record_sha256=raw_sha,
        )
        return [ev], diags
