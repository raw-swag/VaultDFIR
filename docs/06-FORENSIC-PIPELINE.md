# 06 — Forensic Pipeline

## 1. Stages
```mermaid
flowchart LR
  A[Upload / inbox import] --> B[Quarantine + stream hash]
  B --> C[Finalise: re-hash, Merkle, manifest, custody]
  C --> D[Post-store verify]
  D --> E[Probe artifact type]
  E --> F[Sandboxed parse -> raw records JSONL + diagnostics]
  F --> G[Normalize -> VDF-Event v1]
  G --> H[Persist events + raw_record_sha256]
  H --> I[Correlation rules -> event_links]
  I --> J[Index FTS]
  J --> K[PARSE_RUN_COMPLETED custody event]
```
Rule: no parse starts until the artifact is `verified`; the parser reads the vault object read-only; the worker re-verifies the digest immediately before parsing (detects at-rest tampering between ingest and parse).

## 2. Parser architecture
```python
class ArtifactParser(Protocol):
    parser_id: str            # "evtx.windows"
    parser_version: str       # semver of OUR adapter; also records upstream lib version
    def probe(self, path: Path) -> ProbeResult: ...        # magic bytes "ElfFile\0", not trust of extension
    def parse(self, path: Path, ctx: ParseContext) -> Iterator[RawRecord | Diagnostic]: ...
class Normalizer(Protocol):
    def normalize(self, rec: RawRecord) -> list[NormalizedEvent] | Diagnostic: ...
```
- **EVTX:** `evtx` (pyevtx-rs; Rust, Apache-2.0/MIT) run in a **subprocess sandbox**: no network, read-only bind mount of the single artifact, tmpfs scratch, rlimits (CPU, address space, output size), wall-clock timeout, non-root, default seccomp. Output = JSONL of `{record_id, timestamp, xml|json}`.
- **Sysmon:** same channel (`Microsoft-Windows-Sysmon/Operational`); a Sysmon normalizer maps `EventData` by event ID. Supported first: 1 ProcessCreate, 3 NetworkConnect, 5 ProcessTerminate, 7 ImageLoad, 8 CreateRemoteThread, 10 ProcessAccess, 11 FileCreate, 12/13/14 Registry, 22 DNSQuery. Unknown IDs retained as generic events (`fields` populated), never dropped silently.
- **Windows Security/System/PowerShell** normalizers (MVP subset): Security 4624/4625/4634/4648/4672/4688/4698/4720/4732/1102; System 7045/104; PowerShell 4104. Each normalizer has a golden test.
- Plug-in registry keyed by `probe()`; unsupported artifacts yield `parse_runs.status = unsupported` with an explicit diagnostic (never a silent skip).

## 3. VDF-Event v1 (normalized)
Common: `event_uid, case_id, artifact_id, parse_run_id, ts_utc, ts_ns, ts_raw, ts_source, host, channel, provider, event_code, record_id, record_index, severity`.
Entity: `user_name, user_sid, logon_id, process_guid, process_id, process_image, parent_process_guid, parent_image, command_line, file_path, registry_key, hashes{}`, `src_ip,src_port,dst_ip,dst_port,protocol`, `fields{}` (all remaining source fields, original names preserved), `raw_record_sha256`.
Naming loosely follows ECS/OCSF concepts but is **not** a compliance claim; mapping table lives in `backend/app/forensics/schema.py`.

## 4. Record provenance
Each event keeps `(artifact_id, record_id, record_index, parser_id, parser_version, parse_run_id)` and `raw_record_sha256` = SHA-256 of the canonical raw record (XML as emitted by the parser). Byte offsets inside the EVTX file are recorded **only if** the parser exposes them (to be verified in Phase 3); otherwise `(record_id, chunk number)` if available, else record_index. The source inspector re-reads the artifact and re-parses that record to show a live comparison against the stored `raw_record_sha256`.
`event_uid` is deterministic (doc 05) so reprocessing with the same parser major version reproduces identical IDs.

## 5. Timestamp normalization
- EVTX `SystemTime` is UTC (FILETIME, 100 ns): store `ts_ns` (ns since Unix epoch), `ts_utc` (µs precision for DB), `ts_raw` (original string), `ts_source` (`System/TimeCreated` or `EventData/UtcTime`).
- Sysmon `UtcTime` is parsed separately and stored in `fields.utc_time`; if it differs from `SystemTime` by > 2 s, emit diagnostic `TS_DIVERGENCE`.
- No timezone guessing for UTC fields. If a source lacks a TZ (future parsers), `tz_assumption` must be explicit in the parse run configuration and shown in UI.
- **No cross-host clock correction by default** (skew unknown); timeline shows `clock_skew_unknown` badge when multiple hosts are merged. Analyst-supplied skew offsets are stored as annotations, never applied to stored `ts_utc`.
- Ordering: `(ts_ns, artifact_id, record_id)` for total determinism.
- Anomalies flagged: timestamps before 2000 or > ingest time + 1 day, out-of-order record IDs, EVTX log-cleared events (1102/104).

## 6. Correlation (deterministic, outside the LLM)
| Rule ID | Links | Keys |
|---|---|---|
| `R-PROC-01` | Sysmon 1 parent→child | `ParentProcessGuid → ProcessGuid` (GUIDs are unique per boot; PIDs are not) |
| `R-PROC-02` | Sysmon 3/11/12-14/22/7/8/10 → process | `ProcessGuid` |
| `R-LOGON-01` | 4624 ↔ 4634/4672/4688 | `TargetLogonId`/`SubjectLogonId`, host, time window |
| `R-PROC-03` | Security 4688 ↔ Sysmon 1 | host + `NewProcessId` + image + ±2 s window (marked `method: heuristic`) |
| `R-USER-01` | same user SID/name across sources | SID preferred |
Every link stores `rule_id`, `rule_version`; heuristic links are labelled and never presented as direct observation. A process tree is a query over `event_links`.

## 7. Search & filtering
Postgres FTS (`websearch_to_tsquery`, parameterised) over command line, image, file path, `fields` text; structured filters for host/user/process/code/time/severity; pagination by keyset `(ts_ns, event_uid)`. No vector index in MVP (doc 07).

## 8. Error & unsupported handling
| Situation | Behaviour |
|---|---|
| Not an EVTX (bad magic) | `unsupported`, artifact stays preserved and verifiable |
| Corrupt chunk/record | Record-level `Diagnostic`; run status `partial`; counts recorded |
| Parser crash/timeout/rlimit | Run `failed`; sandbox killed; **evidence untouched**; custody `PARSE_RUN_FAILED` |
| Unknown Sysmon event ID | Generic event, `fields` kept |
| Schema version drift (Sysmon config) | Diagnostic with observed field set |
| Reprocess | New `parse_run`; old run retained; UI shows diff counts; findings keep pointing at the run they cited |

## 9. Integration approach (design only)
Plaso/Timesketch: export normalized events as JSONL/CSV; import CSV/dfTimewolf-style records as a *derived* artifact type with provenance to the imported file. Velociraptor offline collector ZIPs: unpack in sandbox, hash each member, treat the ZIP as the original artifact. Hayabusa/Sigma: run externally, import detections as `event_links(link_type=detection)` with rule IDs; licence review required before bundling.

## 10. Test datasets
Lab-generated: Windows VM + Sysmon (SwiftOnSecurity-style config, licence checked) + scripted benign/malicious activity (Atomic Red Team). Public samples only after licence verification (U5) and recorded in `datasets/PROVENANCE.md`. Every dataset has an `expected_events.yaml` golden file.
