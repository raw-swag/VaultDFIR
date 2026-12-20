# 05 — Data & Database Design

PostgreSQL 16+ (to be pinned at Phase 2), SQLAlchemy 2.x + Alembic migrations. Metadata in Postgres; binary artifacts on a content-addressed filesystem store. **Signed envelopes are the integrity source of truth; relational columns are an index** (doc 04 §6).

## 1. Storage boundary
| Data | Location | Mutability |
|---|---|---|
| Original artifact bytes | `/vault/objects/sha256/ab/cd/<sha256>` | Write-once, `0444`, directory `0555` after finalise |
| Leaf list `leaves.bin`, manifest envelope | `/vault/meta/<artifact_id>/` | Write-once |
| Quarantine (uploads in progress) | `/vault/quarantine/<upload_id>` | Temporary; purged on failure |
| Signed custody envelopes | Postgres `custody_events.envelope` + exportable JSONL | Insert-only |
| Derived data (events, links, findings) | Postgres | Versioned by `parse_run_id` / `ai_run_id`; never overwrites originals |
| Signer head log, keys | signer volume (SQLite + key file) | Signer-owned |

Content addressing: duplicates of the *same bytes* map to one blob but remain separate `artifacts` rows (separate custody history).

## 2. Entity relationship diagram
```mermaid
erDiagram
  users ||--o{ case_members : has
  cases ||--o{ case_members : has
  cases ||--o{ artifacts : contains
  artifacts }o--|| blobs : "bytes"
  artifacts ||--|| manifests : "described by"
  cases ||--o{ custody_events : chain
  cases ||--o{ checkpoints : anchors
  checkpoints ||--o{ timestamp_tokens : witnessed
  artifacts ||--o{ parse_runs : "parsed by"
  parse_runs ||--o{ events : produces
  events ||--o{ event_links : "src/dst"
  cases ||--o{ ai_runs : analysed
  ai_runs ||--o{ findings : produces
  findings ||--o{ finding_citations : cites
  events ||--o{ finding_citations : "cited by"
  cases ||--o{ export_packages : exports
  users ||--o{ sessions : owns
  key_registry ||--o{ custody_events : "signed under"
```

## 3. Tables (key columns)
Types: `uuid` = UUIDv7 generated app-side; `ts` = `timestamptz`; `hex32` = `char(64)` lowercase hex with CHECK.

**users**(id uuid PK, username citext UNIQUE, display_name, password_hash (Argon2id), global_role enum[admin,user,auditor], is_active bool, created_at ts, last_login_at ts)
**sessions**(id PK = SHA-256 of opaque token, user_id FK, created_at, expires_at, last_seen_at, ip inet, user_agent) — token stored hashed.
**api_tokens**(id, user_id, name, token_hash, scopes text[], expires_at, revoked_at)
**cases**(id, case_number UNIQUE, title, description, classification, legal_hold bool, status enum[open,archived], created_by FK, created_at, retention_until ts NULL)
**case_members**(case_id FK, user_id FK, case_role enum[case_lead,analyst,reviewer,auditor], PRIMARY KEY(case_id,user_id))
**blobs**(sha256 hex32 PK, size_bytes bigint CHECK ≥0, chunk_size int, tree_size bigint, merkle_root hex32, leaf_list_sha256 hex32, storage_path, created_at, deleted_at NULL)
**artifacts**(id, case_id FK, blob_sha256 FK NULL after retention delete, original_filename (display only), media_type, size_bytes, status enum[quarantined,verified,failed,deleted], acquisition jsonb, ingested_by FK, ingested_at, manifest_id FK)
**manifests**(id, artifact_id FK UNIQUE, envelope jsonb NOT NULL, manifest_hash hex32, key_id hex32, created_at)
**custody_events**(case_id FK, seq bigint, event_id uuid UNIQUE, event_type, event_hash hex32 UNIQUE, prev_hash hex32, occurred_at ts, actor_user_id, subject jsonb, envelope jsonb NOT NULL, key_id, PRIMARY KEY(case_id, seq), CHECK(seq ≥ 0), UNIQUE(case_id, prev_hash))
**checkpoints**(id, case_id, seq, head_hash, envelope jsonb, issued_at)
**timestamp_tokens**(id, checkpoint_id FK, tsa_name, token bytea, attested_time ts, verified bool, verified_at)
**key_registry**(seq PK, action enum[endorse,revoke], key_id, pubkey bytea, not_before, not_after NULL, compromise_effective_from NULL, envelope jsonb)
**audit_log**(id bigserial, at ts, user_id, case_id NULL, action, target_type, target_id, ip, prev_hash, entry_hash) — hash-chained, insert-only
**parse_runs**(id, artifact_id FK, parser_id, parser_version, started_at, finished_at, status enum[running,succeeded,partial,failed,unsupported], records_total, records_ok, records_failed, diagnostics jsonb, record_tree_root hex32 NULL, input_sha256 hex32 (denormalised copy of artifact digest), custody_event_seq)
**events**(event_uid text PK ["evt_"+base32(SHA256(artifact_sha256|parser_id|major|record_locator))[:26]], case_id, artifact_id, parse_run_id, ts_utc timestamptz, ts_ns bigint, ts_raw text, ts_source text, host text, channel text, provider text, event_code int, record_id bigint, record_index bigint, severity, user_name, user_sid, logon_id text, process_guid, process_id, process_image, parent_process_guid, command_line, src_ip inet, src_port, dst_ip inet, dst_port, file_path, registry_key, hashes jsonb, fields jsonb (normalised remainder), raw_record_sha256 hex32, raw_record zstd bytea/xml, search tsvector GENERATED)
**event_links**(id, case_id, src_event_uid, dst_event_uid, link_type enum[parent_of,same_logon,network_from,file_by,…], rule_id text, rule_version text)
**ai_runs**(id, case_id, requested_by, question, template_id, template_version, retrieval_spec jsonb, retrieved_event_uids text[], input_sha256 hex32, model_name, model_digest, runtime, runtime_version, params jsonb (temp, seed, ctx), prompt_version, started_at, finished_at, outcome enum[findings,abstained,rejected,error], raw_output zstd bytea, validator_report jsonb)
**findings**(id, case_id, ai_run_id NULL, kind enum[observation,hypothesis,gap], title, description, evidence_strength enum[direct,corroborated,inference,insufficient], uncertainty text, status enum[proposed,verified,rejected,edited], reviewed_by, reviewed_at, origin enum[ai,analyst])
**finding_citations**(finding_id FK, event_uid FK, role enum[supports,context,contradicts], quoted_fields jsonb, PK(finding_id,event_uid,role))
**export_packages**(id, case_id, created_by, created_at, package_sha256, manifest jsonb, recipient_note, advisory_valid_until, encrypted bool, custody_event_seq)
**jobs**(id, type, payload jsonb, status, run_after, attempts, locked_by, locked_at, last_error) — `SELECT … FOR UPDATE SKIP LOCKED`
**legal_drafts**(id, case_id, kind enum[bsa63_annex,certin_report], content jsonb, status enum[draft,superseded], created_by, created_at)

## 4. Constraints & integrity enforcement
- `custody_events`, `checkpoints`, `key_registry`, `audit_log`: **no UPDATE/DELETE** — (a) app DB role has only INSERT/SELECT; (b) `BEFORE UPDATE OR DELETE` triggers `RAISE EXCEPTION`; (c) `TRUNCATE` revoked. A DB superuser can still bypass; that is why signatures, signer head log and witnesses exist.
- A deferred constraint trigger checks `seq = max(seq)+1` and `prev_hash = previous.event_hash` on insert (defence in depth; signer is the primary gate).
- `events` and `findings` carry FKs to their run; deleting a run is only via retention workflow with a custody event.
- Hex columns: `CHECK (col ~ '^[0-9a-f]{64}$')`.
- Row-level case authorization is enforced in the service layer; Postgres RLS added in Phase 6 as defence in depth.

## 5. Indexes
`events`: (case_id, ts_utc, event_uid), (case_id, host, ts_utc), (case_id, event_code, ts_utc), (case_id, process_guid), (case_id, parent_process_guid), (case_id, logon_id), (artifact_id, record_id), GIN(search), GIN(fields jsonb_path_ops), BRIN(ts_utc) optional for large tables. `custody_events`: PK(case_id, seq), UNIQUE(event_hash). `event_links`: (case_id, src_event_uid), (case_id, dst_event_uid). `jobs`: (status, run_after). Partitioning of `events` by case deferred until measured need.

## 6. Migrations
Alembic, linear history, one migration per PR, reversible where possible; destructive migrations require ADR. CI runs `alembic upgrade head` on empty DB and `alembic downgrade base` smoke test; a migration test asserts triggers/privileges exist.

## 7. Retention and deletion semantics
- Default: **no deletion**. Cases may be archived (read-only).
- `legal_hold = true` blocks any deletion.
- Retention delete (policy `retention_until` passed, hold false): two-person approval (CaseLead + Admin), blob bytes removed, `blobs.deleted_at` set, artifact `status=deleted`, **manifest, hashes, custody events kept** (proves existence and former integrity), derived events/findings either kept (policy) or purged with `RETENTION_DELETE` custody event listing counts.
- CERT-In 180-day log retention is the *organisation's* obligation for its ICT logs; the vault enforces only its own configured retention and never auto-deletes before it.
- Backups contain deleted data until rotation; document in DR guide.
