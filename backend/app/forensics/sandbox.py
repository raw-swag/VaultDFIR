"""Subprocess sandbox runner for forensic parsers (SAT-05)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.forensics.schema import Diagnostic, RawRecord


@dataclass(frozen=True)
class SandboxResult:
    status: str  # "completed" | "partial" | "failed"
    records: list[RawRecord]
    diagnostics: list[Diagnostic]


def _build_sandbox_env() -> dict[str, str]:
    """Minimal environment with no secrets or proxy variables."""
    env: dict[str, str] = {}
    for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PYTHONPATH"):
        if key in os.environ:
            env[key] = os.environ[key]
    env["PYTHONNOUSERSITE"] = "1"
    backend_root = str(Path(__file__).resolve().parents[2])
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{backend_root}{os.pathsep}{existing_pp}" if existing_pp else backend_root
    return env


def run_parser_sandbox(
    *,
    worker_module: str,
    artifact_path: Path,
    timeout_seconds: int = 30,
    max_output_bytes: int = 64 * 1024 * 1024,
) -> SandboxResult:
    """Execute a parser worker module in an isolated subprocess with resource limits."""
    with tempfile.TemporaryDirectory(prefix="vdf_sandbox_") as tmpdir:
        cmd = [
            sys.executable,
            "-m",
            worker_module,
            str(artifact_path.resolve()),
        ]
        try:
            proc = subprocess.run(  # noqa: S603
                cmd,
                cwd=tmpdir,
                env=_build_sandbox_env(),
                capture_output=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(
                status="failed",
                records=[],
                diagnostics=[
                    Diagnostic(
                        code="SANDBOX_TIMEOUT",
                        severity="error",
                        message=f"Parser exceeded {timeout_seconds}s wall-clock timeout",
                    )
                ],
            )
        except OSError as exc:
            return SandboxResult(
                status="failed",
                records=[],
                diagnostics=[
                    Diagnostic(
                        code="SANDBOX_EXEC_ERROR",
                        severity="error",
                        message=f"Failed to launch parser sandbox: {exc}",
                    )
                ],
            )

        if len(proc.stdout) > max_output_bytes:
            return SandboxResult(
                status="failed",
                records=[],
                diagnostics=[
                    Diagnostic(
                        code="SANDBOX_OUTPUT_LIMIT",
                        severity="error",
                        message=f"Parser output exceeded {max_output_bytes} bytes",
                    )
                ],
            )

        records: list[RawRecord] = []
        diagnostics: list[Diagnostic] = []
        had_error = proc.returncode != 0

        for line_no, raw_line in enumerate(proc.stdout.splitlines(), start=1):
            if not raw_line.strip():
                continue
            try:
                obj = json.loads(raw_line.decode("utf-8", errors="replace"))
            except json.JSONDecodeError as exc:
                diagnostics.append(
                    Diagnostic(
                        code="SANDBOX_MALFORMED_OUTPUT",
                        severity="error",
                        message=f"Malformed JSONL at line {line_no}: {exc}",
                    )
                )
                had_error = True
                continue

            kind = obj.get("kind")
            if kind == "record":
                records.append(RawRecord.model_validate(obj["payload"]))
            elif kind == "diagnostic":
                diag = Diagnostic.model_validate(obj["payload"])
                diagnostics.append(diag)
                if diag.severity == "error":
                    had_error = True

        if proc.returncode != 0:
            stderr_msg = proc.stderr.decode("utf-8", errors="replace").strip()[:500]
            diagnostics.append(
                Diagnostic(
                    code="SANDBOX_NONZERO_EXIT",
                    severity="error",
                    message=f"Parser exited with code {proc.returncode}: {stderr_msg}",
                )
            )
            return SandboxResult(
                status="failed" if not records else "partial",
                records=records,
                diagnostics=diagnostics,
            )

        status = "partial" if had_error else "completed"
        return SandboxResult(status=status, records=records, diagnostics=diagnostics)
