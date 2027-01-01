"""Draft-only BSA §63 annexure and CERT-In incident report assemblers (Phase 6)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel


class ComplianceDraftResponse(BaseModel):
    case_id: str
    draft_type: str
    banner: str
    markdown: str
    generated_at: str


_BSA_BANNER = "DRAFT — UNSIGNED — REQUIRES EXTERNAL COUNSEL REVIEW BEFORE FILING"
_CERTIN_BANNER = "DRAFT — UNSIGNED — REVIEW BEFORE SUBMISSION TO CERT-IN"


def generate_bsa_63_annex_draft(
    case: dict[str, Any],
    evidence_list: list[dict[str, Any]],
    custody_events: list[dict[str, Any]],
) -> ComplianceDraftResponse:
    """Generate a DRAFT BSA §63 electronic evidence annexure."""
    now = datetime.now(UTC).isoformat()
    lines = [
        f"> **{_BSA_BANNER}**",
        "",
        f"# BSA §63 Certificate Annexure (DRAFT) — {case.get('case_id')}",
        "",
        f"- **Case Title:** {case.get('title', '')}",
        f"- **Generated At:** `{now}`",
        f"- **Custody Events Recorded:** {len(custody_events)}",
        "",
        "## Electronic Records",
        "",
    ]
    for ev in evidence_list:
        lines.append(
            f"- `{ev.get('evidence_id')}` | {ev.get('filename')} | "
            f"SHA-256: `{ev.get('sha256_hex')}`"
        )
    lines.extend(
        [
            "",
            "## Signatory Block (UNSIGNED)",
            "- Name: __________________________",
            "- Designation: ___________________",
            "- Date: __________________________",
            "- Signature: _____________________",
        ]
    )
    return ComplianceDraftResponse(
        case_id=str(case.get("case_id", "")),
        draft_type="bsa_63_annex",
        banner=_BSA_BANNER,
        markdown="\n".join(lines),
        generated_at=now,
    )


def generate_certin_draft(
    case: dict[str, Any],
    findings: list[dict[str, Any]],
) -> ComplianceDraftResponse:
    """Generate a DRAFT CERT-In 6-hour incident report."""
    now = datetime.now(UTC).isoformat()
    lines = [
        f"> **{_CERTIN_BANNER}**",
        "",
        f"# CERT-In Incident Report (DRAFT) — {case.get('case_id')}",
        "",
        f"- **Case Title:** {case.get('title', '')}",
        f"- **Generated At:** `{now}`",
        f"- **Findings Count:** {len(findings)}",
        "",
        "## Summary of Findings",
        "",
    ]
    for f in findings:
        summary = f.get("summary") or f.get("description", "")
        lines.append(f"- **[{f.get('severity', 'unknown')}]** {f.get('title')}: {summary}")
    lines.extend(
        [
            "",
            "## Signatory Block (UNSIGNED)",
            "- Point of Contact: ______________",
            "- Date: __________________________",
        ]
    )
    return ComplianceDraftResponse(
        case_id=str(case.get("case_id", "")),
        draft_type="certin_incident",
        banner=_CERTIN_BANNER,
        markdown="\n".join(lines),
        generated_at=now,
    )
