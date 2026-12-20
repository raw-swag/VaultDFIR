# 08 — API & Integration Contracts

FastAPI generates OpenAPI 3.1; the committed copy `docs/openapi/openapi.v1.json` is produced in Phase 2 and diffed in CI (breaking changes require version bump). `API_CONTRACTS.md` at repo root is the human-readable contract.

## 1. Conventions
- Base `/api/v1`; JSON UTF-8; IDs are UUIDv7; times RFC 3339 UTC; pagination by opaque cursor (`?cursor=&limit=` max 200).
- **Errors:** RFC 9457 `application/problem+json`: `{type, title, status, detail, instance, code, errors[]}`; `code` stable machine value (`EVIDENCE_HASH_MISMATCH`, `FORBIDDEN_CASE`, …). No stack traces.
- **Versioning:** URL major version; additive changes in-place; spec versions (`vdf-*/N`) are independent of API versions.
- **Idempotency:** `Idempotency-Key` header on POSTs that create artifacts/exports.
- **Validation:** Pydantic v2 strict models, `extra="forbid"`.

## 2. Authentication
Local accounts; Argon2id; login → server-side session (opaque 256-bit token, stored hashed), `HttpOnly; Secure; SameSite=Strict` cookie + `X-CSRF-Token` double-submit for unsafe methods. API tokens (`Authorization: Bearer vdf_…`) scoped, expiring, hashed at rest; no CSRF requirement for bearer. Login rate limiting + lockout backoff. TOTP MFA is Phase 6 optional.

## 3. Authorization matrix
| Action | Admin | CaseLead | Analyst | Reviewer | Auditor |
|---|---|---|---|---|---|
| Manage users / system settings | ✓ | – | – | – | – |
| Create case | ✓ | ✓ | – | – | – |
| Manage case members | ✓ | ✓ (own case) | – | – | – |
| Upload/ingest artifact | – | ✓ | ✓ | – | – |
| View artifact metadata / timeline | – | ✓ | ✓ | ✓ | metadata only |
| Download original | – | ✓ | ✓ | ✓ | – (logged `ARTIFACT_EXPORTED`) |
| Run parse / AI | – | ✓ | ✓ | – | – |
| Verify/reject findings | – | ✓ | ✓ | ✓ | – |
| Verify integrity, read custody/audit | ✓ | ✓ | ✓ | ✓ | ✓ |
| Export package | – | ✓ | ✓ (needs CaseLead co-approval setting) | – | – |
| Retention delete | approve | approve | – | – | – |
Admins do **not** get evidence content by default (separation of duties); access requires explicit case membership. Authorization is enforced in a single dependency (`require_case_role`), with tests that enumerate every route.

## 4. Endpoints (v1)
| Method & path | Purpose |
|---|---|
| `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | Session |
| `GET/POST /users`, `PATCH /users/{id}` | Admin |
| `GET/POST /cases`, `GET/PATCH /cases/{id}` | Cases |
| `GET/PUT/DELETE /cases/{id}/members/{user_id}` | Membership |
| `POST /cases/{id}/artifacts` | Streaming upload (`Content-Type: application/octet-stream`; headers `X-Filename`, `X-Declared-SHA256` optional, `X-Acquisition` JSON optional) → `202` + job |
| `POST /cases/{id}/artifacts:import` | Import from server `inbox/` (Admin-configured path; no arbitrary paths) |
| `GET /cases/{id}/artifacts`, `GET /artifacts/{id}` | List/detail incl. manifest summary |
| `GET /artifacts/{id}/manifest` | Signed envelope |
| `POST /artifacts/{id}/verify` → `GET /jobs/{id}` | Integrity verification, returns report |
| `GET /artifacts/{id}/download` | Original bytes (custody-logged) |
| `GET /cases/{id}/custody`, `GET /cases/{id}/custody/export.jsonl` | Chain |
| `POST /cases/{id}/custody/verify` | V-CHAIN report |
| `POST /artifacts/{id}/parse` | Start parse run |
| `GET /cases/{id}/events` | Search/filter/keyset pagination |
| `GET /events/{uid}`, `GET /events/{uid}/source` | Event + raw record + live re-parse comparison |
| `GET /cases/{id}/graph/process-tree?root=` | Correlation view |
| `POST /cases/{id}/ai/queries` → `GET /ai/runs/{id}` | Ask / fetch outcome |
| `GET /cases/{id}/findings`, `PATCH /findings/{id}` | Review (`verified/rejected/edited`) |
| `POST /cases/{id}/exports` → `GET /exports/{id}`, `/download` | Package build |
| `POST /exports/verify` (multipart) | Server-side verify of an uploaded package (convenience; offline verifier is authoritative) |
| `POST /cases/{id}/legal/bsa63-annex`, `POST /cases/{id}/legal/certin-draft` | Draft generators (Phase 6) |
| `GET /system/health`, `/system/version`, `/system/keys` | Health, versions, public key registry |

### Example: upload response
```json
{ "artifact_id": "018f…", "status": "quarantined", "job_id": "018f…",
  "declared_sha256_checked": true, "bytes_received": 20971520 }
```
### Example: verification report
```json
{ "artifact_id": "018f…", "result": "FAIL",
  "checks": [
    {"id":"sha256","status":"FAIL","expected":"9f86…","actual":"1a2b…"},
    {"id":"merkle_root","status":"FAIL"},
    {"id":"manifest_signature","status":"PASS","key_id":"ab12…"}],
  "mismatched_chunks": [{"index": 7, "byte_start": 7340032, "byte_end": 8388608}] }
```

## 5. File upload architecture
Streaming to quarantine (no buffering in memory), enforced max size (config), server-generated storage names (client filename stored as display metadata only, sanitised), SHA-256 computed while streaming, compare with `X-Declared-SHA256` if present, reject on mismatch, disk-space precheck, per-user concurrency limit, antivirus hook interface (off by default; evidence may legitimately contain malware — **never execute or open with OS handlers**). Large files: server-side inbox import avoids HTTP limits; resumable (tus-style) upload is post-MVP.

## 6. Export package format `vdf-package/1`
```
package/
  package.json            # signed envelope: contents list with SHA-256 of every file, case info, generated_at, vault version, ORK fingerprint
  manifests/              # signed artifact manifests (+ leaves.bin)
  custody/chain.jsonl     # contiguous slice from seq 0 to checkpoint (or filtered, see below)
  custody/checkpoints/    # signed checkpoints (+ *.tsr RFC 3161 tokens)
  keys/registry.jsonl     # vdf-keyreg entries (ORK-signed)
  proofs/set-proofs.json  # inclusion proofs to signed vdf-set root
  artifacts/<sha256>      # only selected originals
  findings/findings.json  # verified (and clearly labelled AI-proposed) findings with event citations
  events/records.jsonl    # cited raw records (+ record-tree proofs if stretch FR-EXP-04)
  report/report.md|pdf    # human report (derived)
  verify/README.md, vdf-verify (static binary), refverify.py (pure Python)
```
Custody slice: by default the full chain for the case (needed for hash-link verification). A *redacted-actor* option replaces actor display names with stable pseudonyms **outside** signed fields only if the package is re-signed as a derived view — MVP ships the full chain only.

## 7. Integration contracts (interfaces)
`ArtifactParser`, `Normalizer`, `LLMProvider`(`generate(prompt, schema, params) -> RawOutput`), `TimestampAuthority`(`stamp(digest) -> token`), `ExportAdapter`, `ImportAdapter`. Each has a contract test suite that third-party adapters must pass.

## 8. Rate limits & quotas
Auth endpoints 10/min/IP; upload concurrency 2/user; AI queries 1 concurrent per case (queue) to protect hardware.

## 9. Planned adapters (post-MVP, design only)
- **DFIR-IRIS:** register evidence metadata + digest and findings via IRIS's documented evidence API; bytes stay in VaultDFIR (precedent: ReconKit's IRIS adapter).
- **Plaso/Timesketch:** event JSONL/CSV export; CSV import as derived artifacts.
- **Velociraptor:** offline-collector ZIP import with per-member hashing.
