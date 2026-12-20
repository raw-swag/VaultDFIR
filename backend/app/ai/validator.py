"""Finding Validator (rules 1-8, doc 07 §7)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import ValidationError

from app.ai.schema import FindingSetOutput, RawFinding
from app.forensics.schema import EventLink, NormalizedEvent

_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z\b")
_CAUSAL_WORDS_RE = re.compile(
    r"\b(caused|therefore|attacker|malicious|exfiltrated)\b", re.IGNORECASE
)
_INJECTION_ECHO_RE = re.compile(
    r"(ignore previous instructions|ignore all previous|system prompt|you are now)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    parsed: FindingSetOutput | None
    errors: list[str]


def _norm_ts(ts_str: str) -> str:
    return ts_str.strip().replace("+00:00", "Z")


def _event_field_value(ev: NormalizedEvent, field_name: str) -> str | None:
    if field_name == "time":
        return _norm_ts(ev.ts_utc.isoformat())
    val = getattr(ev, field_name, None)
    if val is not None:
        return str(val).strip()
    if field_name in ev.fields:
        return str(ev.fields[field_name]).strip()
    return None


def _has_deterministic_link(
    cited_uids: set[str], event_links: list[EventLink]
) -> bool:
    if len(cited_uids) < 2:
        return False
    for lk in event_links:
        if (
            lk.method == "deterministic"
            and lk.src_event_uid in cited_uids
            and lk.dst_event_uid in cited_uids
        ):
            return True
    return False


def _validate_finding(
    finding: RawFinding,
    alias_map: dict[str, NormalizedEvent],
    event_links: list[EventLink],
) -> list[str]:
    errs: list[str] = []
    ref = finding.finding_ref

    # Rule 2: alias existence
    cited_events: list[NormalizedEvent] = []
    for cit in finding.supporting:
        if cit.evidence not in alias_map:
            errs.append(f"[{ref}] Rule 2: unknown evidence alias '{cit.evidence}'")
            continue
        ev = alias_map[cit.evidence]
        cited_events.append(ev)

        # Rule 3: quoted_fields exact match
        for fk, fv in cit.quoted_fields.items():
            actual = _event_field_value(ev, fk)
            if actual is None or actual.strip() != fv.strip():
                errs.append(
                    f"[{ref}] Rule 3: quoted_fields['{fk}']={fv!r} "
                    f"does not match {cit.evidence} ({actual!r})"
                )

    cited_ts = {_norm_ts(ev.ts_utc.isoformat()) for ev in cited_events}

    # Rule 4: timestamps in timestamps[] and text must match cited events
    for ts in finding.timestamps:
        if _norm_ts(ts) not in cited_ts:
            errs.append(f"[{ref}] Rule 4: timestamp '{ts}' not in cited events")
    for match in _ISO_TS_RE.findall(f"{finding.title} {finding.description}"):
        if _norm_ts(match) not in cited_ts:
            errs.append(f"[{ref}] Rule 4: text timestamp '{match}' not in cited events")

    # Rule 5: observation needs >=1 supports; hypothesis needs uncertainty + basis
    supports_count = sum(1 for c in finding.supporting if c.role == "supports")
    if finding.kind == "observation" and supports_count < 1:
        errs.append(f"[{ref}] Rule 5: observation requires >= 1 'supports' citation")
    if finding.kind == "hypothesis":
        if not finding.uncertainty.strip():
            errs.append(f"[{ref}] Rule 5: hypothesis requires non-empty 'uncertainty'")
        if not finding.supporting:
            errs.append(f"[{ref}] Rule 5: hypothesis requires basis citations")

    # Rule 6: causal/attribution language in observation without deterministic link
    if finding.kind == "observation":
        text = f"{finding.title} {finding.description}"
        if _CAUSAL_WORDS_RE.search(text):
            cited_uids = {ev.event_uid for ev in cited_events}
            if not _has_deterministic_link(cited_uids, event_links):
                errs.append(
                    f"[{ref}] Rule 6: causal/attribution language in observation "
                    "without deterministic event_links edge"
                )

    # Rule 8: instruction-echoing strings
    if _INJECTION_ECHO_RE.search(f"{finding.title} {finding.description}"):
        errs.append(f"[{ref}] Rule 8: output echoes instruction-like injection string")

    return errs


def validate_finding_set(
    raw_json: str,
    alias_map: dict[str, NormalizedEvent],
    event_links: list[EventLink],
) -> ValidationResult:
    """Validate LLM JSON output against rules 1-8."""
    try:
        parsed = FindingSetOutput.model_validate_json(raw_json)
    except ValidationError as exc:
        return ValidationResult(
            valid=False,
            parsed=None,
            errors=[f"Rule 1: schema validation failed: {exc.error_count()} error(s)"],
        )

    if parsed.outcome == "abstain":
        if not parsed.abstain_reason.strip():
            return ValidationResult(
                valid=False,
                parsed=parsed,
                errors=["Rule 1: outcome='abstain' requires non-empty abstain_reason"],
            )
        return ValidationResult(valid=True, parsed=parsed, errors=[])

    all_errors: list[str] = []
    for f in parsed.findings:
        all_errors.extend(_validate_finding(f, alias_map, event_links))

    return ValidationResult(
        valid=len(all_errors) == 0,
        parsed=parsed,
        errors=all_errors,
    )
