# CLAUDE.md — VaultDFIR durable project context

**Read this file, `PROJECT_STATE.md` and the relevant `docs/` files before every task.** This file is the persistent source of truth for rules; `docs/` hold the design; `PROJECT_STATE.md` holds progress.

## 1. What VaultDFIR is
Local-First Digital Evidence Integrity & AI-Assisted Investigation Workbench. Tagline: *Every finding traceable. Every investigation reproducible.* Self-hosted, single-organization MVP. Not a SIEM/EDR/imaging suite; do not rebuild Velociraptor, Autopsy, Plaso, Timesketch, DFIR-IRIS.

## 2. Priorities (in order)
Correctness → Security → Evidence integrity → Reproducibility → Maintainability → Privacy → Performance → Simplicity → Usability → Measurable differentiation. No showmanship, no premature optimisation.

## 3. Architecture rules (do not violate without an ADR)
1. Originals are write-once; never modified by the application; hash them **before** any processing.
2. Derived data is stored separately and is reproducible (versioned parser/prompt/model; deterministic IDs).
3. Signed envelopes are the integrity source of truth; DB columns are an index.
4. Hashing/Merkle/signing/chain logic lives only in the Rust core (`core/`); `tools/refverify` is an independent verifier built from `spec/`.
5. The API/worker never hold the signing key; only `signer` does.
6. AI output is analytical metadata, never evidence. Findings must cite existing event IDs; the validator rejects unsupported claims; abstain when evidence is missing.
7. No external LLM API by default. No outbound network from api/worker except an admin-configured TSA.
8. Evidence content, filenames, model output are untrusted input everywhere.
9. Single-organization; no multi-tenancy; no blockchain; no endpoint agent; no auto legal signing in MVP.
10. Spec identifiers (`vdf-manifest/1`, `vdf-merkle-sha256-v1`, `vdf-custody/1`, …) change only with a version bump + vectors.

## 4. Claims we never make (in code, UI, docs, reports)
Guaranteed court admissibility · 100% tamper detection · zero hallucination · automatic legal compliance · legally valid certification · "operator-signed" when the vault signed · that a Merkle proof shows relevance/authenticity.

## 5. Engineering conventions
- Languages: Rust (core), Python 3.12 (backend), TypeScript (frontend). Strong typing: `mypy --strict` on core Python modules, `clippy -D warnings`, `tsc --noEmit`.
- Explicit errors (no bare `except`), structured logging with no evidence content, config via env/secrets files, secure defaults, pinned dependencies.
- No fake implementations: no placeholder production functions, hardcoded success, mock data as detections. Mocks/synthetic fixtures only in clearly marked tests/demos.
- New dependency/framework/DB/pattern ⇒ justification + licence check; significant ⇒ ADR.
- Security-critical paths need review by **both** developers (see CODEOWNERS): `core/`, `spec/`, `backend/app/custody/`, `backend/app/auth/`, AI validator, `deploy/`.
- Defensive security only; authorized systems; synthetic/lab evidence for development.

## 6. Git safety
Do **not** commit, push, delete branches, force-push, rewrite history or change production configuration unless the user explicitly authorizes it. Never overwrite existing work without understanding it.

## 7. Phase execution protocol
Commands (case/spacing-insensitive): `EXECUTE PHASE 1…6`, `STATUS`, `REVIEW PHASE N`, `FIX PHASE N`, `RESUME`, `ARCHITECTURE REVIEW`, `EXPLAIN MODULE [NAME]`, `PAUSE`.

On `EXECUTE PHASE N`:
1. Read CLAUDE.md, PROJECT_STATE.md, relevant docs. 2. Identify exact objectives (`docs/11`). 3. Verify predecessor gate evidence in PROJECT_STATE.md — if missing, report the blocker, don't build. 4. Inspect repo state (git status, existing code/tests). 5. Produce a concise checklist. 6. Implement the whole phase in the repository (not snippets). 7. Write/update automated tests. 8. Run checks; **never claim a test passed unless it was executed and observed**. 9. Fix defects. 10. Security + architecture review. 11. Update docs/ADRs. 12. Update PROJECT_STATE.md. 13. Output the completion report (PHASE, IMPLEMENTED, FILES CHANGED, TEST RESULTS, SECURITY REVIEW, ACCEPTANCE CRITERIA, KNOWN LIMITATIONS, PROJECT STATE, NEXT COMMAND). 14. **Stop.** Never auto-start the next phase.
If blocked by environment/access: document the exact blocker and continue independent safe tasks.

## 8. Scope-change protocol
Explain issue → alternatives → affected components → security/maintenance impact → recommendation → record ADR. No silent architecture changes.

## 9. Testing requirements
See `docs/10`. Minimum: unit + property tests for crypto, vectors, differential tests vs `refverify`, tamper matrix, integration tests, parser goldens, AI validator tests, SAT security tests, CI gates. Phases complete only when gate evidence is recorded.

## 10. Where things are
`docs/00…12` design · `spec/` normative formats + vectors · `core/` Rust · `tools/refverify/` · `backend/` · `frontend/` · `deploy/` · `datasets/` (provenance required) · `API_CONTRACTS.md` · `DEVELOPMENT_GUIDE.md`.
