# 10 — Testing & Evaluation

Rule: **no test is reported as passed unless it was executed and its output observed.** Results are recorded in `PROJECT_STATE.md` with command, date, commit.

## 1. Test pyramid
| Layer | Tools | Scope |
|---|---|---|
| Rust unit/property | `cargo test`, `proptest` | hashing, chunking, Merkle build/proof, JCS, envelopes, chain, key file |
| Rust fuzz | `cargo-fuzz` (smoke in CI, long run nightly) | manifest/envelope/chain parsers, proof verifier |
| Python unit | `pytest` | services, validators, normalizers, authz |
| Integration | `pytest` + Testcontainers/Compose | API↔Postgres↔vault↔signer, upload end-to-end, migrations |
| Differential | pytest vs `refverify.py` | Rust vs independent Python verifier on identical inputs |
| Parser golden | `pytest` + fixtures | expected-events YAML per dataset |
| AI evaluation | `pytest -m ai_eval` (not on every CI run) | doc 07 §10 |
| E2E | Playwright | login→ingest→verify→timeline→AI→export→offline verify |
| Security | SAT list, `semgrep`, `bandit`, `trivy`, ZAP baseline | doc 09 §13 |
| Performance | `criterion` (Rust), `locust`/scripts | baselines, regression thresholds |

## 2. Cryptographic test vectors
- SHA-256 (NIST CAVP samples); **RFC 6962/9162 Merkle** known-answer trees (sizes 0..33) and inclusion proofs; RFC 8032 Ed25519 vectors; RFC 8785 JCS vectors (incl. key ordering, Unicode, number forms); DSSE PAE examples; hand-computed VDF vectors committed in `spec/vectors/*.json` (inputs, intermediate hashes, final roots/signatures).
- Rule: vectors are generated **once** by the reference process, reviewed by both developers, and then frozen; changing one requires a spec-version bump.
- Property tests: for random data and sizes, every leaf's proof verifies; any single-bit change to leaf/proof/root/index/size fails; proofs for different `tree_size` fail.

## 3. Parser datasets
Lab-generated EVTX/Sysmon (primary, our own licence), plus verified-licence public samples (U5). Each has `expected_events.yaml` (record IDs, key fields), malformed variants (truncated, bit-flipped chunk header, huge record), and a "log cleared" sample. Golden tests assert exact normalized output; changes require reviewer sign-off.

## 4. AI grounding tests
Unit tests for each validator rule with crafted bad outputs (invented alias, altered timestamp, wrong process name, causal wording in observation, missing uncertainty). Evaluation sets E-1…E-5 in doc 07 §10; seeds and model digests recorded; report published in `docs/eval/` per run.

## 5. Performance benchmarks (baseline then regress)
Reference machine specified in the report (CPU, RAM, disk, GPU). Measure: ingest+hash+Merkle MB/s for 100 MB/1 GB/5 GB; verify MB/s; parse records/s and peak RSS for EVTX 100 MB; timeline query p50/p95 on 1 M events; AI tokens/s and end-to-end latency per tier. **No number from the research PDFs is used as a target.**

## 6. Tamper matrix (must be 100% detected — as test outcomes)
| ID | Mutation | Expected |
|---|---|---|
| T-01..03 | Flip 1 bit in first/middle/last chunk | V-ART FAIL, correct chunk range |
| T-04 | Append 1 byte / truncate 1 byte | FAIL (size, last chunk) |
| T-05 | Swap two chunks | FAIL, both indexes |
| T-06 | Replace artifact with other valid file | FAIL |
| T-07 | Edit manifest field | signature FAIL |
| T-08 | Edit leaves.bin | `leaf_list_sha256` FAIL |
| T-09 | Edit custody event payload | hash/signature FAIL |
| T-10 | Delete middle event | seq gap FAIL |
| T-11 | Reorder two events | prev_hash FAIL |
| T-12 | Insert forged event (no key) | signature FAIL |
| T-13 | Replay event from other case | `case_id` binding FAIL |
| T-14 | Replay manifest signature as custody signature | PAE type FAIL |
| T-15 | Truncate tail; head known from checkpoint | FAIL (head mismatch) |
| T-16 | Truncate tail; **no** external head | PASS-with-warning — documents the limitation explicitly |
| T-17 | Rollback DB to older consistent state; signer head log newer | FAIL |
| T-18 | Use revoked key after `compromise_effective_from` | FAIL / untrusted |
| T-19 | Modify package file | package hash FAIL |
| T-20 | Wrong ORK fingerprint pinned | key chain FAIL |

## 7. Threat-model validation
Quarterly (and each phase gate): walk STRIDE table, confirm each control has a test ID; red-team exercise in Phase 6 by the *other* developer than the code owner.

## 8. Reproducibility tests
Re-ingest same bytes → identical digest, root, leaf list; manifest differs only in IDs/time fields (documented list). Re-parse same artifact/parser → identical `event_uid` set and `raw_record_sha256`s. Package built twice with fixed clock/IDs → byte-identical. Docker build determinism checked for Rust binaries (best effort, recorded).

## 9. CI gates (all PRs)
`cargo fmt --check`, `cargo clippy -D warnings`, `cargo test`, `cargo audit`, `cargo deny check`; `ruff`, `mypy --strict` (core modules), `pytest -q`; `eslint`, `tsc --noEmit`, `vitest`; `pip-audit`, `npm audit`; migration smoke; OpenAPI diff; secrets scan (gitleaks). Nightly: long fuzz, AI eval subset, Trivy.
