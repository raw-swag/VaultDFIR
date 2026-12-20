# 09 — Security & Privacy Threat Model

Scope: single-organization self-hosted deployment. Defensive use only; authorized evidence only.

## 1. Assets
A1 original artifacts · A2 signing keys (VSK, ORK) · A3 custody chain & checkpoints · A4 derived events/findings · A5 credentials/sessions · A6 personal data inside evidence · A7 model files and prompts.

## 2. Attack surface
Web UI/API (authN, upload, search), file parsers, Postgres, signer socket, Ollama endpoint, Docker host, backups, CI/supply chain, export packages (recipient side), TSA connector.

## 3. Trust boundaries
See doc 03 §4. Highest-trust: signer + key volume; untrusted: everything from users, files, and the model.

## 4. STRIDE (per component)
| Component | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| API | Credential stuffing → Argon2id, lockout, MFA(P6) | Param tampering → Pydantic strict, authz per route | Unattributed actions → audit_log + custody | Over-broad responses → per-role serializers, no evidence in logs | Large uploads/slow clients → size caps, timeouts, concurrency limits | IDOR → `require_case_role` + route-enumeration test |
| Upload/Vault | Filename spoof → server-named | Overwrite/replace blob → write-once, 0444, content-addressed, verify-before-use | Deny ingest → signed INGESTED event | Path leak → no client paths | Disk fill → quotas, precheck | Symlink/path traversal → never use client path; `O_NOFOLLOW`, resolve & prefix check |
| Parser sandbox | — | Malformed EVTX → memory-safe Rust parser, record-level diagnostics | Silent skip → diagnostics mandatory | Read other cases → single-file read-only mount | CPU/RAM bombs → rlimits, timeout | Parser RCE → non-root, no network, seccomp default, tmpfs |
| Signer | Rogue caller → unix socket perms, peer-cred check | Out-of-order signing → seq/prev_hash policy | Key use unlogged → every call logged | Key extraction → encrypted at rest, no export API | Flooding → rate limit | Arbitrary-sign → typed requests only |
| PostgreSQL | Stolen DB creds → secrets files, network-internal | Row edits → signed envelopes, append-only triggers | — | Backup leak → encrypted backups | Query bombs → statement timeout | Role abuse → least-privilege roles (app/migrator/readonly) |
| Ollama/LLM | Fake model swap → digest pinned | Prompt injection → §8 | Untraceable runs → ai_runs | Data egress → internal network | Long generations → token caps | Tool abuse → no tools |
| Export packages | Fake package → signature chain to ORK | Tampering in transit → package signature + per-file hashes | — | Over-disclosure → explicit selection, manifest of contents, review step | — | — |

## 5. File-ingestion & malicious-file handling
- Evidence may be malware: never execute, never auto-open, never render; downloads as `application/octet-stream` + `Content-Disposition: attachment` + `X-Content-Type-Options: nosniff`.
- Filename sanitisation for display; storage path derived only from SHA-256.
- Archives are **not** auto-extracted in MVP (no zip-slip/zip-bomb surface); future extraction in sandbox with entry-count/size/ratio limits and path normalisation.
- Magic-byte probing; extension ignored for type decisions.
- Parser output size capped; JSON depth limited; XML parsed with entity expansion disabled (defusedxml-equivalent) in any Python XML handling.

## 6. Web security
SQL injection: SQLAlchemy bound parameters only; lint rule bans f-string SQL; FTS via `websearch_to_tsquery`. SSRF: no user-supplied URLs fetched; TSA/LLM endpoints are admin-config, allow-listed, resolved at startup, private-range check on TSA; redirects disabled. CSRF: SameSite=Strict cookie + token. XSS: React escaping, no `dangerouslySetInnerHTML`, strict CSP (`default-src 'self'`; no inline scripts), AI/evidence strings rendered as text; Markdown reports rendered with a sanitiser and no raw HTML. CORS: same-origin only. Security headers via proxy. Session fixation: rotate on login. Brute-force: rate limits.

## 7. Key protection
See doc 04 §8. Key never in API/worker memory; signer is a separate process/container/volume; ORK offline; rotation/revocation procedures documented and drilled; secrets never in env vars baked into images or logs; `docker inspect` leak checks in CI.

## 8. AI prompt injection through untrusted evidence
Threat: log fields (CommandLine, URLs, usernames) containing instructions or delimiter forgeries. Controls: data/instruction separation in prompt, delimiter neutralisation, length caps, no tools, schema-constrained output, validator requiring exact-match quotes, alias indirection (model cannot cite arbitrary IDs), UI plain-text rendering, adversarial test corpus, *human verification gate*. Residual risk: a poisoned log can still bias a summary toward misleading but validly-cited statements; mitigations = show cited raw records beside each finding, mark `contradicts` citations, require analyst verification.

## 9. Privacy & sensitive information
- Data classification per case (`classification`); evidence stays on-prem; no telemetry; logs contain IDs and counts, **not** evidence content or command lines (structured logging scrubber + test).
- Collect host identifiers (MAC, geolocation) **only** when a case policy enables it with a recorded justification and authorisation reference; default off.
- Minimisation in exports (doc 04 §9); AI context limited to retrieved events.
- Access reviews: Auditor role can list who accessed what via `audit_log`.
- Legal review required before claims about DPDP Act compliance (doc 01 L8).

## 10. Supply chain
Pinned lockfiles (`Cargo.lock`, `uv.lock`/`requirements.txt` with hashes, `package-lock.json`); CI: `cargo audit` + `cargo deny` (licences), `pip-audit`, `npm audit --omit=dev`, `trivy` image scan, CycloneDX SBOM artifact; Dependabot/Renovate; minimal base images (distroless/slim) pinned by digest; GitHub Actions pinned by SHA; reproducible-build notes for the Rust binaries; model files verified by SHA-256; no `curl | sh` in Dockerfiles.

## 11. Backup & disaster recovery
Nightly `pg_dump` + vault rsync snapshot (encrypted, e.g. restic/age); keys backed up **separately**; documented RPO/RTO targets (set in Phase 6); **restore drill** = restore to a clean host, run `vdf verify --all` and chain verification, compare heads to the last witnessed checkpoint. A backup restored *older* than the last witnessed checkpoint is reported as a rollback.

## 12. Residual risks (explicit)
Host-root compromise; signer key theft before detection; operator collusion with all witnesses; unvalidated legal assumptions; model-driven misleading-but-cited summaries; side channels on shared hardware.

## 13. Security acceptance tests (traceable IDs)
| ID | Test |
|---|---|
| SAT-01 | Path traversal filenames (`../../etc/passwd`, absolute, NUL, Unicode tricks) never affect storage paths |
| SAT-02 | Writing to `objects/` from api container fails; blob mutation detected by verify |
| SAT-03 | Every route denies cross-case access (generated from OpenAPI route table) |
| SAT-04 | SQLi corpus against all search params returns no data leak/500s |
| SAT-05 | Malformed/truncated/bomb EVTX terminates within limits; evidence unchanged |
| SAT-06 | Signer rejects: rewind, gap, wrong prev_hash, unknown type, oversized payload |
| SAT-07 | Chain edit/delete/reorder/insert detected by V-CHAIN (matrix doc 10 §6) |
| SAT-08 | AI injection corpus: 0 successful instruction-following; fabricated aliases rejected |
| SAT-09 | api/worker cannot reach internet (egress test), ollama network is internal |
| SAT-10 | Logs contain no evidence content (canary strings in events never appear in logs) |
| SAT-11 | CSRF: unsafe methods without token rejected; XSS payloads in event fields render inert |
| SAT-12 | Dev key refused in production mode |
| SAT-13 | Restore drill passes verify and detects rolled-back state |
