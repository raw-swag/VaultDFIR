"""Timestamp normalization and anomaly diagnostics (doc 06 §5)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.forensics.schema import Diagnostic

_MIN_VALID_TS = datetime(2000, 1, 1, tzinfo=UTC)


def parse_utc_timestamp(raw: str) -> tuple[datetime, int]:
    """Parse an ISO-8601 or Sysmon UtcTime string into (utc_datetime, ts_ns)."""
    cleaned = raw.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    elif " " in cleaned and "T" not in cleaned and "+" not in cleaned:
        # Sysmon UtcTime format: "YYYY-MM-DD HH:MM:SS.fff"
        cleaned = cleaned.replace(" ", "T", 1) + "+00:00"

    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    else:
        dt = dt.astimezone(UTC)

    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    delta = dt - epoch
    ts_ns = (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1_000
    return dt, ts_ns


def check_timestamp_anomalies(
    *,
    ts_utc: datetime,
    ingest_time: datetime,
    record_id: int,
    record_index: int,
    prev_record_id: int | None,
    sysmon_utc_time: str | None = None,
) -> list[Diagnostic]:
    """Emit diagnostics for out-of-range timestamps, out-of-order IDs, and divergence."""
    diags: list[Diagnostic] = []

    if ts_utc < _MIN_VALID_TS:
        diags.append(
            Diagnostic(
                code="TS_BEFORE_2000",
                severity="warning",
                message=f"Timestamp {ts_utc.isoformat()} is before 2000-01-01",
                record_id=record_id,
                record_index=record_index,
            )
        )
    if ts_utc > ingest_time + timedelta(days=1):
        diags.append(
            Diagnostic(
                code="TS_FUTURE",
                severity="warning",
                message=f"Timestamp {ts_utc.isoformat()} is more than 1 day after ingest",
                record_id=record_id,
                record_index=record_index,
            )
        )
    if prev_record_id is not None and record_id <= prev_record_id:
        diags.append(
            Diagnostic(
                code="RECORD_ID_OUT_OF_ORDER",
                severity="warning",
                message=(
                    f"Record ID {record_id} is not strictly greater than previous {prev_record_id}"
                ),
                record_id=record_id,
                record_index=record_index,
            )
        )
    if sysmon_utc_time:
        try:
            sysmon_dt, _ = parse_utc_timestamp(sysmon_utc_time)
            if abs((sysmon_dt - ts_utc).total_seconds()) > 2.0:
                diags.append(
                    Diagnostic(
                        code="TS_DIVERGENCE",
                        severity="warning",
                        message=(
                            f"Sysmon UtcTime ({sysmon_dt.isoformat()}) diverges from "
                            f"SystemTime ({ts_utc.isoformat()}) by > 2s"
                        ),
                        record_id=record_id,
                        record_index=record_index,
                    )
                )
        except ValueError:
            diags.append(
                Diagnostic(
                    code="TS_SYSMON_INVALID",
                    severity="warning",
                    message=f"Invalid Sysmon UtcTime: {sysmon_utc_time}",
                    record_id=record_id,
                    record_index=record_index,
                )
            )
    return diags
