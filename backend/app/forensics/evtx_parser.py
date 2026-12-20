"""EVTX and lab-EVTX-JSONL parser adapter."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from app.forensics.sandbox import SandboxResult, run_parser_sandbox
from app.forensics.schema import Diagnostic, ParseContext, ProbeResult, RawRecord

EVTX_MAGIC = b"ElfFile\x00"
LAB_EVTX_MAGIC = b"# VDF-EVTX-JSONL/1"


class EvtxParser:
    parser_id = "evtx.windows"
    parser_version = "1.0.0"
    upstream_version = "pyevtx-rs/0.8"

    def probe(self, path: Path) -> ProbeResult:
        try:
            with path.open("rb") as fh:
                header = fh.read(32)
        except OSError as exc:
            return ProbeResult(
                supported=False,
                parser_id=self.parser_id,
                format_name="unknown",
                reason=f"cannot read header: {exc}",
            )

        if header.startswith(EVTX_MAGIC):
            return ProbeResult(
                supported=True,
                parser_id=self.parser_id,
                format_name="windows_evtx",
            )
        if header.startswith(LAB_EVTX_MAGIC):
            return ProbeResult(
                supported=True,
                parser_id=self.parser_id,
                format_name="vdf_evtx_jsonl",
            )
        return ProbeResult(
            supported=False,
            parser_id=self.parser_id,
            format_name="unknown",
            reason="magic bytes do not match ElfFile\\0 or VDF-EVTX-JSONL/1",
        )

    def parse_sandboxed(self, path: Path, ctx: ParseContext) -> SandboxResult:
        return run_parser_sandbox(
            worker_module="app.forensics.evtx_worker",
            artifact_path=path,
            timeout_seconds=ctx.timeout_seconds,
            max_output_bytes=ctx.max_output_bytes,
        )

    def parse(self, path: Path, ctx: ParseContext) -> Iterator[RawRecord | Diagnostic]:
        result = self.parse_sandboxed(path, ctx)
        yield from result.records
        yield from result.diagnostics
