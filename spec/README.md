# VaultDFIR Specification (`spec/`)

This directory holds the normative format definitions, JSON Schemas, and frozen
test vectors for VaultDFIR.

## Layout
- `schemas/` — JSON Schemas for signed objects and domain contracts
  (e.g., `vdf-manifest/1`, `vdf-custody/1`, `vdf-checkpoint/1`, `vdf-keyreg/1`,
  `vdf-set/1`, `vdf-package/1`).
- `vectors/` — Frozen cryptographic and canonicalization test vectors used by
  both the Rust core (`core/`) and the independent Python reference verifier
  (`tools/refverify/`).

## Rules
- Spec identifiers (`vdf-manifest/1`, `vdf-merkle-sha256-v1`, `vdf-custody/1`, …)
  change only with a version bump and updated vectors.
- Changes in `spec/` require review by **both** developers (see
  `.github/CODEOWNERS`).
- **Phase 0 status:** empty skeleton only. Normative specs and vectors are added
  in Phase 1.
