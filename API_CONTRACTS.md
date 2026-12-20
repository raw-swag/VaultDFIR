# API_CONTRACTS.md — v1 (design contract; OpenAPI generated in Phase 2)

Authoritative detail: `docs/08-API-AND-INTEGRATION-CONTRACTS.md`. After Phase 2 the generated `docs/openapi/openapi.v1.json` is the machine-readable source and CI fails on undocumented drift.

## Conventions
Base path `/api/v1` · JSON UTF-8 · UUIDv7 IDs · RFC 3339 UTC · cursor pagination · `Idempotency-Key` on creating POSTs · errors as RFC 9457 `application/problem+json` with stable `code`.

## Auth
Session cookie (`HttpOnly; Secure; SameSite=Strict`) + `X-CSRF-Token`, or `Authorization: Bearer vdf_<token>` (scoped, expiring). Roles: `admin`, `case_lead`, `analyst`, `reviewer`, `auditor` (matrix in doc 08 §3). Admin ≠ evidence access.

## Endpoint index
| Area | Endpoints |
|---|---|
| Auth | `POST /auth/login` · `POST /auth/logout` · `GET /auth/me` |
| Users | `GET/POST /users` · `PATCH /users/{id}` |
| Cases | `GET/POST /cases` · `GET/PATCH /cases/{id}` · `GET/PUT/DELETE /cases/{id}/members/{user_id}` |
| Evidence | `POST /cases/{id}/artifacts` · `POST /cases/{id}/artifacts:import` · `GET /cases/{id}/artifacts` · `GET /artifacts/{id}` · `GET /artifacts/{id}/manifest` · `POST /artifacts/{id}/verify` · `GET /artifacts/{id}/download` |
| Custody | `GET /cases/{id}/custody` · `GET /cases/{id}/custody/export.jsonl` · `POST /cases/{id}/custody/verify` |
| Forensics | `POST /artifacts/{id}/parse` · `GET /cases/{id}/events` · `GET /events/{uid}` · `GET /events/{uid}/source` · `GET /cases/{id}/graph/process-tree` |
| AI | `POST /cases/{id}/ai/queries` · `GET /ai/runs/{id}` · `GET /cases/{id}/findings` · `PATCH /findings/{id}` |
| Export | `POST /cases/{id}/exports` · `GET /exports/{id}` · `GET /exports/{id}/download` · `POST /exports/verify` |
| Legal (P6) | `POST /cases/{id}/legal/bsa63-annex` · `POST /cases/{id}/legal/certin-draft` |
| System | `GET /system/health` · `/system/version` · `/system/keys` |
| Jobs | `GET /jobs/{id}` |

## Key schemas (summary)
- **Problem:** `{type,title,status,detail,instance,code,errors[]}`
- **UploadAccepted:** `{artifact_id,status,job_id,declared_sha256_checked,bytes_received}`
- **VerificationReport:** `{artifact_id,result: PASS|FAIL,checks[{id,status,expected?,actual?,key_id?}],mismatched_chunks[{index,byte_start,byte_end}]}`
- **Event:** VDF-Event v1 (doc 06 §3)
- **FindingSet:** `vdf-finding-set/1` (doc 07 §6); stored findings add `finding_id, source_artifact_ids, analysis_method, model_name, model_digest, prompt_version, ai_run_id, status`.
- **Signed objects:** `vdf-manifest/1`, `vdf-custody/1`, `vdf-checkpoint/1`, `vdf-keyreg/1`, `vdf-set/1`, `vdf-package/1` (doc 04, doc 08 §6) — **format versions are independent of API version**.

## Versioning & stability
Additive changes within `/v1`; breaking changes → `/v2`; spec-version bumps for any signed-format change; deprecations announced in `docs/CHANGELOG` with at least one phase of overlap.

## Behavioural guarantees
Download of originals and exports are custody-logged; verification endpoints never modify evidence; AI endpoints return `outcome: findings|abstained|rejected|error`; no endpoint accepts arbitrary filesystem paths.
