# 11 — Implementation Roadmap

Estimates assume two part-time students (~15–20 h/week each). Calendar durations are planning guesses, not commitments. **A phase is complete only when its test gate was executed and passed; generated code alone never completes a phase.**

## 0. Team model
- **D1 — Systems/Security/Crypto lead:** Rust core, signer, key mgmt, custody, verification, packages' verifier, security testing.
- **D2 — Backend/Forensics/AI/App lead:** FastAPI, DB, parsers, timeline, AI service, frontend, reports.
- **Shared contracts (jointly owned, change requires both approvals):** `spec/` (formats, vectors, JSON Schemas), `docs/openapi`, event schema, finding schema, `CLAUDE.md`.
- **Review rules (CODEOWNERS):** anything in `core/`, `spec/`, `backend/app/custody/`, `backend/app/auth/`, `backend/app/ai/validator*`, `deploy/` needs **both** developers. Others need the non-author.
- **Integration checkpoints:** IC-1 (end P1) spec freeze v1; IC-2 (mid P2) signer protocol + envelope storage; IC-3 (end P3) event schema freeze; IC-4 (mid P4) finding schema + validator; IC-5 (end P5) package format freeze.

## 1. Repository layout (created in Phase 1)
```
vaultdfir/
  CLAUDE.md  PROJECT_STATE.md  DEVELOPMENT_GUIDE.md  API_CONTRACTS.md
  docs/                         # this folder
  spec/                         # normative formats, JSON Schemas, vectors/
  core/                         # Rust workspace
    crates/vdf-core/            # hash, chunk, merkle, jcs, envelope, manifest, chain, keys, verify
    crates/vdf-cli/             # `vdf` binary
    crates/vdf-signer/          # signer daemon (policy-enforcing)
  tools/refverify/              # independent pure-Python verifier (built from spec)
  backend/app/{api,auth,cases,evidence,custody,forensics,timeline,ai,export,reports,db,core}/
  backend/migrations/  backend/tests/
  frontend/                     # React + TS + Tailwind (Vite)
  deploy/                       # docker-compose.yml, Dockerfiles, env examples
  datasets/                     # synthetic + PROVENANCE.md
  scripts/                      # demo and CI helper scripts
  .github/workflows/
```

## 2. Phase 1 — Foundation & Cryptographic Evidence Core  (≈ 3–4 wks)
**Objective:** an independent, tested cryptographic core and CLI: ingest → manifest → custody → verify → detect tamper.
**Prerequisites:** architecture approved (this stage).
| Task | Owner | Files/modules |
|---|---|---|
| Repo bootstrap, CI skeleton, lint/format configs, CODEOWNERS | D1 (+D2 review) | root, `.github/` |
| Spec docs + JSON Schemas for manifest/custody/checkpoint/keyreg; vector generator | D1 + D2 | `spec/` |
| Streaming SHA-256, fixed chunker, RFC 9162 Merkle (build, inclusion proof, verify) | D1 | `core/crates/vdf-core/{hash,merkle}` |
| JCS canonicalization (+RFC 8785 vectors), PAE envelope, Ed25519 sign/verify (strict) | D1 | `vdf-core/{jcs,envelope,sign}` |
| Manifest builder/verifier; leaf-list sidecar; localization report | D1 | `vdf-core/manifest` |
| Key management: `vdf-key/1` encrypted file, ORK/VSK init, keyreg endorse/revoke | D1 | `vdf-core/keys` |
| Custody chain (JSONL store trait), checkpoints, V-CHAIN | D1 | `vdf-core/custody` |
| `vdf` CLI: `keys init`, `ingest`, `verify artifact|chain|manifest`, `prove`, `verify-proof`, `localize` | D1 | `vdf-cli` |
| Signer daemon skeleton + policy tests (can run in-process for Phase 1) | D1 | `vdf-signer` |
| Independent Python reference verifier from the **spec only** | D2 | `tools/refverify/` |
| Domain-model contracts (Pydantic mirrors of schemas), shared fixtures | D2 | `backend/app/core/models` |
| Tamper matrix T-01…T-20 harness; differential tests; property tests; fuzz targets | D1 + D2 | `core/**/tests`, `scripts/` |
| Benchmarks on named reference machine | D1 | `criterion` benches |
**Acceptance (AC-P1):**
1. `vdf ingest test.bin` yields SHA-256, Merkle root, signed manifest, custody event #0/#1.
2. `vdf verify artifact` passes; flipping a byte → FAIL with chunk range.
3. `vdf verify chain` passes; T-07…T-20 behave exactly as doc 10 §6 (T-16 yields explicit warning).
4. RFC/NIST vectors pass in Rust **and** `refverify.py`; differential tests agree on ≥ 1,000 random inputs.
5. Key file encryption round-trip; dev key flagged; revoked-key test passes.
**Test gate:** all CI gates (doc 10 §9) green on core; 60 s fuzz smoke with no crash; benchmark report committed.
**Completion requirements:** spec v1 frozen (IC-1); `PROJECT_STATE.md` updated with executed test outputs; ADR changes recorded; both devs reviewed crypto code.

## 3. Phase 2 — Backend, Case Management & Secure Evidence Vault  (≈ 3–4 wks)
**Prereq:** P1 gate passed.
| Task | Owner | Files |
|---|---|---|
| FastAPI skeleton, config, structured logging, problem+json errors | D2 | `backend/app/{api,core}` |
| Postgres schema + Alembic migrations, append-only triggers, roles | D2 (+D1 review) | `backend/migrations`, `db/` |
| AuthN (Argon2id, sessions, CSRF, API tokens), RBAC + case membership | D2 (+D1 review) | `auth/`, `cases/` |
| Vault store (quarantine→finalise→write-once), post-store verify, job runner | D1 | `evidence/`, `worker/` |
| Streaming upload + inbox import, client-hash check | D2 | `evidence/api` |
| Signer integration (unix socket client), custody persistence of envelopes, head-log cross-check | D1 | `custody/` |
| Verification endpoints/jobs (artifact, chain) | D1 | `evidence/verify` |
| Docker Compose (api, worker, signer, postgres, proxy), secure defaults | D1 + D2 | `deploy/` |
| OpenAPI export + CI diff; `API_CONTRACTS.md` sync | D2 | `docs/openapi` |
| Consistency tests (DB↔vault↔signer): crash during finalise, orphan blobs, duplicate uploads | D1 + D2 | `backend/tests/integration` |
**Acceptance:** US-1, US-2, US-3 via HTTP; SAT-01/02/03/06/07 pass; DB role cannot UPDATE/DELETE custody; killing the worker mid-ingest leaves no verified artifact without manifest+custody; Compose up from clean clone with documented steps.
**Gate:** integration suite green on fresh Compose; route-enumeration authz test; migration up/down smoke.
**Completion:** IC-2 recorded; PROJECT_STATE updated.

## 4. Phase 3 — Forensic Parsing & Timeline Engine  (≈ 3–4 wks)
**Prereq:** P2 gate.
| Task | Owner |
|---|---|
| Parser interfaces; sandbox runner (rlimits, no network, tmpfs); EVTX adapter on `evtx` | D2 (+D1 sandbox review) |
| Sysmon + Security/System/PowerShell normalizers; VDF-Event v1; deterministic `event_uid` | D2 |
| Timestamp normalization + anomaly diagnostics | D2 |
| Provenance + source inspector API (re-parse & compare `raw_record_sha256`) | D2 |
| Correlation rules R-PROC/R-LOGON/R-USER → `event_links` | D2 |
| Search/filter API, FTS, keyset pagination | D2 |
| Parse-run custody events, record tree root (for FR-EXP-04) | D1 |
| Lab dataset generation (Windows VM, Sysmon, Atomic Red Team) + expected-events goldens; malformed corpus | D1 + D2 |
| Parser sandbox escape/DoS tests (SAT-05) | D1 |
**Acceptance:** US-4, FR-PAR-01..04, FR-TL-01/02; golden tests exact; reparse reproducibility 100%; malformed corpus never crashes the worker or alters evidence; timeline query baselines recorded.
**Gate:** parser goldens + SAT-05 + reproducibility tests green. **Completion:** IC-3 event schema freeze.

## 5. Phase 4 — Local AI Forensic Investigation Engine  (≈ 3–4 wks)
**Prereq:** P3 gate (stable event schema).
| Task | Owner |
|---|---|
| `LLMProvider` + Ollama adapter; model import with digest pinning; `vdf-ai doctor` tiering | D2 |
| Retrieval planner/budgeting; evidence-card builder with sanitisation | D2 |
| Prompt v1, JSON schema, repair loop | D2 |
| Validator (rules 1–8) with unit tests per rule | D2 + D1 (security review) |
| `ai_runs`/`findings` persistence, custody events, review API | D2 |
| Offline verification (`internal` network, egress test SAT-09) | D1 |
| Evaluation harness, scenario sets E-1…E-5, report generator | D2 + D1 (adversarial set) |
| Hardware benchmarks per tier; model selection ADR | D2 |
**Acceptance:** US-5, US-7; FR-AI-01..04; SAT-08/09; E-1…E-5 baseline report with CI intervals; gates recorded in ADR.
**Gate:** validator tests 100%; adversarial corpus run; offline egress test; evaluation report committed. **Completion:** IC-4.

## 6. Phase 5 — Investigation Workbench & Reporting  (≈ 4 wks)
**Prereq:** P4 gate (contracts stable).
| Task | Owner |
|---|---|
| App shell, auth, RBAC-aware navigation, design system (Tailwind), a11y baseline | D2 |
| Case overview, evidence repository, verification UI (shows per-check results, chunk ranges) | D2 + D1 (verification UX semantics) |
| Custody history viewer + chain verification | D2 |
| Timeline (virtualised), filters, source-record inspector | D2 |
| AI investigation UI: query, findings list, citations side-by-side with raw records, verify/reject | D2 |
| Process-tree/investigation graph (Cytoscape.js or similar; licence check) — stretch | D2 |
| Report generator (Markdown→HTML/PDF), package builder, `vdf-verify` bundling, `refverify.py` bundling | D1 (package/verify), D2 (report) |
| Selective disclosure UI (artifact-level; record-level stretch) | D2 + D1 |
| E2E Playwright suite; accessibility audit (axe) | D2 |
**Acceptance:** US-6, FR-EXP-01..03, FR-UI-01; a **fresh machine** verifies an exported package offline using only the bundled verifier; recipients' package excludes unselected artifacts; WCAG-AA checks on core flows.
**Gate:** E2E green; package verification by independent environment (clean container without the backend); a11y automated checks. **Completion:** IC-5 package format freeze.

## 7. Phase 6 — Hardening, Compliance Assistance & Pilot  (≈ 4 wks)
**Prereq:** P5 gate.
| Task | Owner |
|---|---|
| Full SAT run; cryptographic attack testing (tamper matrix extended, key-compromise drill) | D1 |
| Malicious-file ingestion campaign; DoS limits tuning | D1 |
| Authz/isolation tests, Postgres RLS defence-in-depth | D2 + D1 |
| AI adversarial re-run on final prompts/models | D2 |
| Performance evaluation & report | D1 + D2 |
| Backup/restore drill + rollback detection (SAT-13); secure deployment guide | D1 |
| Optional RFC 3161 integration + verification; checkpoint witnessing options | D1 |
| **Legal revalidation:** fetch official BSA/Schedule, CERT-In Directions/forms, DPDP text; counsel review | D2 (coordination) + external counsel |
| §63 annex drafter (DRAFT, unsigned) and CERT-In draft assembler | D2 |
| Optional age-encrypted packages (FR-EXP-05) | D1 |
| Pilot with synthetic + authorised datasets; feedback; final technical report & demo | D1 + D2 |
**Acceptance:** all SAT pass or have recorded accepted-risk; restore drill passes; legal outputs carry DRAFT banners and unsigned signatory blocks; pilot report written; docs complete.
**Gate:** full CI + nightly suites green; red-team report by non-owner; legal checklist signed off by counsel (or explicitly marked pending).

## 8. Dependency rule
P(n+1) may begin only when P(n)'s gate evidence is recorded in `PROJECT_STATE.md`. If a predecessor interface is unstable, raise a blocker; do not build on assumptions.

## 9. Risk register (top)
R1 Rust+Python+TS overload for 2 devs → strict scope, spec/vectors, reuse libs. R2 Hardware insufficient for LLM → tiers, templates, abstention. R3 Legal misinterpretation → draft-only, counsel review. R4 No validated customer → discovery plan, pilot commitments before P5 UX polish. R5 EVTX parser edge cases → fuzz/golden corpus, upstream issue tracking. R6 Scope creep (agent, blockchain) → ADR-gated.
