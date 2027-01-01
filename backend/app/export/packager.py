"""Report generator and selective-disclosure export package builder (Phase 5)."""

from __future__ import annotations

import hashlib
import html
import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class ExportRequest(BaseModel):
    selected_evidence_ids: list[str] | None = Field(default=None)


class ReportResponse(BaseModel):
    case_id: str
    markdown: str
    html: str
    generated_at: str


_OFFLINE_VERIFIER_SCRIPT = '''#!/usr/bin/env python3
"""Standalone offline verifier for VaultDFIR export packages (vdf-export-package/1)."""

import hashlib
import json
import sys
from pathlib import Path


def verify_package(package_dir: Path) -> int:
    manifest_path = package_dir / "manifest.json"
    if not manifest_path.exists():
        print("FAIL: manifest.json missing", file=sys.stderr)
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "vdf-export-package/1":
        print(f"FAIL: unsupported schema {manifest.get('schema')}", file=sys.stderr)
        return 1

    files = manifest.get("files", {})
    failures = 0
    for rel_path, expected_sha in files.items():
        target = package_dir / rel_path
        if not target.exists():
            print(f"FAIL: missing file {rel_path}", file=sys.stderr)
            failures += 1
            continue
        actual_sha = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            print(
                f"FAIL: checksum mismatch for {rel_path} "
                f"(expected {expected_sha}, got {actual_sha})",
                file=sys.stderr,
            )
            failures += 1
        else:
            print(f"OK: {rel_path}")

    if failures:
        print(f"VERIFICATION FAILED ({failures} error(s))", file=sys.stderr)
        return 1
    print(f"VERIFICATION PASSED ({len(files)} file(s) verified)")
    return 0


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    sys.exit(verify_package(root))
'''


def _filter_evidence(
    evidence_list: list[dict[str, Any]],
    selected_evidence_ids: list[str] | None,
) -> list[dict[str, Any]]:
    if selected_evidence_ids is None:
        return list(evidence_list)
    allowed = set(selected_evidence_ids)
    return [ev for ev in evidence_list if ev.get("evidence_id") in allowed]


def generate_case_report(
    case: dict[str, Any],
    evidence_list: list[dict[str, Any]],
    custody_events: list[dict[str, Any]],
    findings: list[dict[str, Any]],
    selected_evidence_ids: list[str] | None = None,
) -> ReportResponse:
    """Generate a Markdown and HTML investigation report for the selected artifacts."""
    now = datetime.now(UTC).isoformat()
    selected = _filter_evidence(evidence_list, selected_evidence_ids)

    lines = [
        f"# VaultDFIR Investigation Report: {case.get('title', case.get('case_id'))}",
        "",
        f"- **Case ID:** `{case.get('case_id')}`",
        f"- **Created By:** `{case.get('created_by', 'unknown')}`",
        f"- **Generated At:** `{now}`",
        f"- **Included Artifacts:** {len(selected)} of {len(evidence_list)}",
        "",
        "## 1. Evidence Artifacts (Selective Disclosure)",
        "",
    ]
    if not selected:
        lines.append("_No evidence artifacts selected._")
    else:
        lines.append("| Evidence ID | Filename | SHA-256 | Size (bytes) |")
        lines.append("|---|---|---|---|")
        for ev in selected:
            lines.append(
                f"| `{ev.get('evidence_id')}` | {ev.get('filename')} | "
                f"`{ev.get('sha256_hex')}` | {ev.get('size_bytes', 0)} |"
            )

    lines.extend(["", "## 2. AI Investigation Findings", ""])
    if not findings:
        lines.append("_No findings recorded._")
    else:
        for f in findings:
            lines.append(
                f"- **[{f.get('status', 'proposed').upper()}] {f.get('title')}** "
                f"(Severity: {f.get('severity')}, Confidence: {f.get('confidence')})"
            )
            lines.append(f"  - {f.get('summary') or f.get('description', '')}")

    lines.extend(["", "## 3. Chain of Custody Summary", ""])
    lines.append(f"Total custody events recorded: **{len(custody_events)}**.")
    lines.append("")
    lines.append("## 4. Offline Verification")
    lines.append("Run `python verify/refverify.py` inside the extracted export package.")

    markdown = "\n".join(lines)
    escaped = html.escape(markdown)
    html_doc = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        '<meta charset="utf-8" />\n'
        f"<title>VaultDFIR Report - {html.escape(str(case.get('case_id', '')))}</title>\n"
        "<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;"
        "padding:0 1rem;line-height:1.5;color:#0f172a}pre{white-space:pre-wrap;"
        "background:#f8fafc;padding:1rem;border:1px solid #e2e8f0;border-radius:6px}</style>\n"
        "</head>\n<body>\n<pre>"
        f"{escaped}"
        "</pre>\n</body>\n</html>\n"
    )
    return ReportResponse(
        case_id=str(case.get("case_id", "")),
        markdown=markdown,
        html=html_doc,
        generated_at=now,
    )


def build_export_package(
    case: dict[str, Any],
    evidence_list: list[dict[str, Any]],
    custody_events: list[dict[str, Any]],
    findings: list[dict[str, Any]],
    selected_evidence_ids: list[str] | None = None,
) -> bytes:
    """Build an offline-verifiable ZIP package with selective disclosure."""
    selected = _filter_evidence(evidence_list, selected_evidence_ids)
    report = generate_case_report(
        case=case,
        evidence_list=evidence_list,
        custody_events=custody_events,
        findings=findings,
        selected_evidence_ids=selected_evidence_ids,
    )

    payloads: dict[str, bytes] = {
        "report.md": report.markdown.encode("utf-8"),
        "report.html": report.html.encode("utf-8"),
        "custody_chain.json": json.dumps(custody_events, indent=2, default=str).encode("utf-8"),
        "findings.json": json.dumps(findings, indent=2, default=str).encode("utf-8"),
        "verify/refverify.py": _OFFLINE_VERIFIER_SCRIPT.encode("utf-8"),
    }

    for ev in selected:
        ev_id = str(ev.get("evidence_id", "unknown"))
        filename = str(ev.get("filename", "artifact")).replace("/", "_").replace("\\", "_")
        payloads[f"evidence/{ev_id}_{filename}.json"] = json.dumps(
            ev, indent=2, default=str
        ).encode("utf-8")

    manifest = {
        "schema": "vdf-export-package/1",
        "case_id": case.get("case_id"),
        "exported_at": report.generated_at,
        "selected_evidence_ids": [ev.get("evidence_id") for ev in selected],
        "files": {
            path: hashlib.sha256(data).hexdigest() for path, data in sorted(payloads.items())
        },
    }

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2).encode("utf-8"))
        for path, data in sorted(payloads.items()):
            zf.writestr(path, data)
    return buf.getvalue()
