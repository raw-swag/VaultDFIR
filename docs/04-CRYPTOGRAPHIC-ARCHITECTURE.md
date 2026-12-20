# 04 — Cryptographic Architecture

Spec identifiers: `vdf-manifest/1`, `vdf-merkle-sha256-v1`, `vdf-custody/1`, `vdf-checkpoint/1`, `vdf-keyreg/1`, `vdf-set/1`, `vdf-package/1`. Any change that alters bytes-on-the-wire increments the identifier. Normative text and test vectors live in `spec/` (created in Phase 1); this document is the design rationale.

## 0. Five things we never conflate
| Property | What provides it | What does **not** |
|---|---|---|
| **Integrity** (bytes unchanged since ingest) | SHA-256 + Merkle root in a signed manifest | Proves nothing about the data's truth or origin |
| **Collection provenance** (where/how it was acquired) | Recorded acquisition metadata (claims by the operator/collector) | Not cryptographically proven unless collector signs it (deferred agent) |
| **Custody history** (who did what in the vault) | Signed, hash-chained events | Cannot cover what happened outside the vault |
| **Trusted time** | RFC 3161 token or independent witness over a checkpoint | The vault clock alone is an unwitnessed claim |
| **Legal admissibility** | Courts, counsel, statute | Never provided by software |

## 1. Hashing model
- **Primary artifact digest:** SHA-256 (FIPS 180-4) over the full byte stream, computed **while streaming the original**, before any parsing. Hex lowercase in all documents. Chosen for universal interoperability (court forms, NSRL, other tools, BSA Schedule practice).
- **Algorithm identifiers:** manifest fields are namespaced: `digests: {"sha256": "..."}`. Additional digests (e.g. `"blake3"`) may be added later without breaking verifiers that ignore unknown *non-critical* keys; a `critical` list names fields verifiers must understand.
- **BLAKE3:** *optional second digest only*, off by default, not used inside the Merkle tree in MVP. Rationale: one construction to analyse and verify cross-language; SHA-256 is hardware-accelerated and fast enough (> 1 GB/s/core with SHA-NI; to be benchmarked, not assumed). Revisit if Phase 1 benchmarks show ingest bound by hashing for multi-GB files (ADR-004).
- MD5/SHA-1 never primary; may be *computed* on request for compatibility reports, labelled non-collision-resistant.

## 2. Chunking
- **Fixed-size chunks, default 1 MiB (1,048,576 B)**, last chunk shorter; chunk size recorded in the manifest. Empty file → zero leaves.
- **FastCDC rejected for MVP (ADR-003):** content-defined chunking optimises *deduplication* of similar data and shifting insertions. Evidence artifacts are immutable files; we need reproducible, trivially re-derivable chunk boundaries, which fixed size gives with no parameter tuning (min/avg/max, gear table, normalisation level). Tamper localization granularity is identical in practice. Reconsider for large-image dedup post-MVP.
- Localization granularity = chunk (default 1 MiB ⇒ byte range `[i·1MiB, min((i+1)·1MiB, size))`). Finer localization possible by re-hashing the suspect chunk in sub-blocks *if* a trusted copy exists; not provided otherwise.

## 3. Merkle tree (`vdf-merkle-sha256-v1`)
RFC 6962/9162 Merkle Hash Tree with SHA-256:
```
leaf(d)    = SHA256(0x00 || d)                       # d = chunk bytes
node(l,r)  = SHA256(0x01 || l || r)
MTH({})    = SHA256("")                              # empty tree
MTH(D[n])  = node(MTH(D[0:k]), MTH(D[k:n]))          # k = largest power of two < n
```
- **Why this and not ad-hoc pairing:** domain-separation prefixes block leaf/node confusion (second-preimage-style) attacks; the RFC split rule avoids duplicate-last-leaf ambiguity (CVE-2012-2459 class); mature test vectors and consistency-proof algorithms exist.
- `tree_size` (number of leaves) is part of every proof and is signed in the manifest.
- **Inclusion proof:** list of sibling hashes (leaf-to-root), plus `leaf_index`, `tree_size`. Verified with RFC 9162 §2.1.3.2 algorithm.
- **Leaf list sidecar** `leaves.bin` = concatenated 32-byte leaf hashes (32 KiB per GiB). Its SHA-256 (`leaf_list_sha256`) is committed in the manifest; this enables localization *without* rebuilding from data.
- **Two levels:** (1) *artifact tree* over chunks (localization); (2) *evidence-set tree* (`vdf-set/1`) over artifact-manifest hashes (leaf = `SHA256(0x00 || event_hash_of_ARTIFACT_INGESTED)`) for selective disclosure across a case; (3) optional *record tree* over parsed raw records of an artifact (see §9).

## 4. Manifest and canonical serialization
- **JSON Canonicalization Scheme (RFC 8785)** is the only serialization that gets hashed or signed. Rules: UTF-8; no floats (all numbers are integers < 2⁵³); timestamps are RFC 3339 UTC strings with `Z`; binary values are lowercase hex; no `null` for absent optional keys (omit them); unknown top-level keys are forbidden for `spec`-versioned objects.
- **Signing envelope (DSSE-style PAE, not a DSSE library dependency):**
```
PAE(type, body) = "DSSEv1" SP LEN(type) SP type SP LEN(body) SP body     # LEN = ASCII decimal byte length
signature       = Ed25519_sign(sk, PAE("application/vnd.vaultdfir.<kind>+json;v=1", JCS(payload)))
envelope        = { "payload": <object>, "payload_type": "...", "signatures": [ {"keyid": "...", "sig": "<base64url>"} ] }
```
  The PAE prefix gives cross-protocol domain separation: a manifest signature can never be replayed as a custody-event signature.
- **Manifest example (`vdf-manifest/1` payload):**
```json
{
  "spec": "vdf-manifest/1",
  "manifest_id": "018f4c1e-....",
  "case_id": "018f4c1d-....",
  "artifact": {
    "artifact_id": "018f4c1e-....",
    "original_filename": "Security.evtx",
    "size_bytes": 20971520,
    "media_type": "application/x-evtx",
    "digests": { "sha256": "9f86d0...a08" },
    "chunking": { "scheme": "fixed", "chunk_size": 1048576 },
    "merkle": { "alg": "vdf-merkle-sha256-v1", "tree_size": 20, "root": "c0ffee...", "leaf_list_sha256": "ab12..." }
  },
  "acquisition": {
    "method": "upload",
    "source_description": "Security log exported from LAB-WS01 by wevtutil",
    "claimed_acquired_at": "2026-12-18T09:30:00Z",
    "collector": { "name": "wevtutil", "version": "10.0.22631" },
    "host_identifiers": {}
  },
  "ingest": {
    "ingested_at": "2026-12-20T10:00:00Z",
    "client_declared_sha256": "9f86d0...a08",
    "client_hash_matched": true,
    "vault_version": "0.1.0", "core_version": "0.1.0"
  },
  "critical": []
}
```
`claimed_acquired_at`, `source_description` and `host_identifiers` are **operator claims**, labelled as such in UI and reports.

## 5. Ed25519 (RFC 8032, pure Ed25519)
- Library: Rust `ed25519-dalek` (BSD-3), verified against RFC 8032 vectors; Python reference verifier uses `cryptography` or PyNaCl. Strict verification (reject non-canonical S, small-order keys).
- `keyid = hex(SHA256(raw 32-byte public key))`.

## 6. Custody events (`vdf-custody/1`)
Payload fields: `spec`, `event_id` (UUIDv7), `case_id`, `seq` (uint, per case, from 0), `prev_hash` (hex; genesis = 64 zeros), `event_type`, `occurred_at` (vault clock, UTC), `actor {user_id, display_name, role, auth_method}`, `subject {artifact_id?, manifest_hash?, finding_id?, ...}`, `data` (type-specific, schema-versioned), `tool {vault_version, core_version, parser_versions{}}`.
```
event_hash_n = SHA256( PAE(type, JCS(payload_n)) )          # payload_n.prev_hash = event_hash_{n-1}
```
Types (MVP): `CASE_CREATED`, `ARTIFACT_INGESTED`, `ARTIFACT_VERIFIED`, `ARTIFACT_VERIFICATION_FAILED`, `ARTIFACT_QUARANTINED`, `ARTIFACT_EXPORTED`, `PARSE_RUN_COMPLETED`, `PARSE_RUN_FAILED`, `FINDING_PROPOSED`, `FINDING_REVIEWED`, `PACKAGE_EXPORTED`, `ACCESS_GRANTED`, `ACCESS_REVOKED`, `CHECKPOINT_ISSUED`, `TIMESTAMP_ATTACHED`, `LEGAL_DRAFT_GENERATED`, `RETENTION_DELETE`. Vault-level key events live in a reserved chain `case_id = 00000000-0000-0000-0000-000000000000`.
- **Source of truth is the signed envelope** (JSONL file in Phase 1; `custody_events.envelope` in Postgres from Phase 2). Relational columns are a derived index and are re-derivable; verification never trusts columns.
- High-volume read/access logging is in a separate `audit_log` (hash-chained, covered by checkpoints but not individually signed) to keep the custody chain meaningful.

## 7. Checkpoints and time
- `vdf-checkpoint/1` = signed `{case_id, seq, head_hash, issued_at, key_id}`; issued every N events/T minutes and **always at export**.
- **Trusted time:** optional RFC 3161 `TimeStampReq` with `messageImprint = SHA256(JCS(checkpoint payload))`, `certReq = true`; token stored beside the checkpoint; verified with a pinned TSA certificate chain (OpenSSL `ts -verify` or a Rust library). TSA URL is admin-configured and allow-listed (SSRF control). Only a 32-byte digest leaves the host.
- **Offline default:** `trusted_time = "none"`; reports state that time is vault-clock-asserted. The system records observed NTP offset at ingest when determinable (informational).
- **Independent witnesses (priority order):** (1) RFC 3161 TSA; (2) org-controlled out-of-band copy of checkpoints (auditor mailbox, separate-account Git repo, printed QR); (3) public transparency/timestamp services (e.g. OpenTimestamps) later; (4) blockchain transaction — **not planned** (ADR-009).
- TSA legal standing in India is **unverified** (U4); until counsel confirms, tokens are described as "independent timestamp evidence", not "qualified".

## 8. Key management
```mermaid
flowchart TB
  ORK["Org Root Key (ORK)\nEd25519, generated offline,\nnever on the server"] -->|endorses via vdf-keyreg| VSK1["Vault Signing Key v1"]
  ORK -->|endorses| VSK2["Vault Signing Key v2 (rotation)"]
  ORK -->|revokes with compromise_effective_from| VSK1
  VSK1 -->|signs| E1[manifests, custody events, checkpoints]
  VSK2 -->|signs| E2[later events]
```
- **Generation:** OS CSPRNG (`getrandom`); `vdf keys init` generates ORK (outputs encrypted file + printable fingerprint for offline storage) and VSK1, then ORK signs a `vdf-keyreg/1` ENDORSE entry `{key_id, pubkey, not_before, not_after?}`.
- **Storage:** VSK lives only in the `signer` volume as `vdf-key/1`: Argon2id (memory ≥ 64 MiB, t ≥ 3 — parameters recorded in file) → XChaCha20-Poly1305. Passphrase supplied at signer start via Docker secret/prompt. Production option (post-MVP): PKCS#11/YubiKey/TPM-backed signer behind the same socket API. Dev mode uses a clearly labelled dev key; production start refuses dev keys.
- **Signer policy:** accepts only typed requests (`sign_manifest`, `append_custody(case_id, seq, prev_hash, payload)`), checks `seq == head_seq+1` and `prev_hash == head_hash` against its own head log, refuses reordering/rewind, rate-limits, logs every call. This caps what a compromised `api` can forge and gives an independent copy of chain heads (detects DB rollback).
- **Rotation:** new VSK endorsed by ORK; `KEY_ROTATED` custody event on the vault chain; old key retained as *verify-only*. Verification uses the key valid at the event's `occurred_at` per the registry.
- **Revocation / compromise:** ORK signs `REVOKE{key_id, compromise_effective_from}`. Events signed after that instant by that key are **untrusted** unless an external timestamp proves they existed earlier. Mandatory post-compromise steps: freeze exports, new VSK, re-verify all artifacts against manifests, re-issue checkpoints with the new key (re-attesting **verified** state only), notify recipients of affected packages.
- **Backup/recovery:** VSK encrypted bundle + ORK encrypted offline copy stored separately from DB backups; recovery drill is a Phase 6 test. Optional Shamir split of ORK (post-MVP).
- **ORK compromise** is catastrophic and cannot be repaired by cryptography alone: re-establish trust out-of-band, new ORK, recipients must be told; history before the compromise is trustworthy only to the extent of earlier external witnesses.
- **Operator signing keys** (individual analysts) are out of the MVP; custody events assert the authenticated actor but the signature is the vault's. Document this honestly in reports: *"vault-attested"*, not *"operator-signed"*.

## 9. Selective disclosure (Pillar 4) — exact guarantees
1. **Artifact-level:** package includes the artifact bytes, its signed manifest, the custody event(s) for it, a set-level inclusion proof to a signed `vdf-set/1` root, and the case checkpoint. Recipient learns: that artifact was in the set of N artifacts at that time. Reveals **N** (tree size) and sibling hashes (opaque). Does **not** reveal other artifacts' content or names.
2. **Record-level (stretch):** a *record tree* is built per parsed artifact: leaf = `SHA256(0x00 || canonical raw record bytes)`, root signed in a `PARSE_RUN_COMPLETED` event. A single record can be disclosed with its inclusion proof. **Limits:** the recipient can verify the record is in the vault's *derived record set*, and that this set was attested by the vault from artifact X (root of X); they **cannot** independently prove the record exists at a given offset in the (undisclosed) original — that requires disclosing 1 MiB chunk(s), which leaks neighbouring bytes. Reports must say so.
3. **Not provided:** redaction of originals, zero-knowledge proofs of relevance, hiding the number of artifacts. A Merkle proof is **not** evidence of relevance, authenticity, or admissibility.
4. **Encryption:** packages may be encrypted to recipient `age` X25519 keys; at rest the vault relies on disk/volume encryption (documented requirement; app-level encryption deferred).
5. **Revocation semantics:** once a package is delivered it cannot be revoked. "Expiry" is advisory metadata in the package unless the recipient uses an in-vault share link (post-MVP), where expiry/revocation is enforced and audited.

## 10. Verification algorithms
**V-ART (artifact):** stream file → recompute SHA-256 and chunk leaves; compare digest to manifest; compute root; compare `root` and `leaf_list_sha256`; on mismatch, compare leaf-by-leaf and emit `[(chunk_index, byte_start, byte_end)]`; verify manifest signature and key validity.
**V-CHAIN:** for n = 0..N: check `seq == n`; `prev_hash == event_hash_{n-1}` (genesis zeros); recompute `event_hash`; verify signature with key valid at `occurred_at`; warn on non-monotonic `occurred_at` (clock skew is possible, not necessarily tamper). Cross-check: last `seq/hash` vs signer head log, latest checkpoint, and any externally held head.
**V-CHECKPOINT:** signature; head matches chain at `seq`; verify RFC 3161 token if present and record the attested time.
**V-PROOF:** RFC 9162 inclusion verification given `(leaf_hash, leaf_index, tree_size, path, root)`; root must equal a signed root.
**V-PKG:** verify package signature → manifests → proofs → chain slice → checkpoints/timestamps → key registry chain up to the pinned ORK fingerprint → (if artifacts included) V-ART. Output is a machine-readable report with each check `PASS/FAIL/SKIPPED(reason)`.

## 11. Threat model and what the structures can/cannot do
| Scenario | Detected? | By what / limits |
|---|---|---|
| Byte flip in stored artifact | Yes | V-ART, localized to chunk |
| Artifact swapped with another valid file | Yes | Digest/root mismatch vs signed manifest |
| Manifest edited in DB | Yes | Signature failure (columns ignored) |
| Single custody event edited/deleted/reordered | Yes | Hash chain + signatures + seq contiguity |
| Truncation of newest events | **Only if** a newer head exists elsewhere | Signer head log, later checkpoint copy, TSA token, exported package. Events after the last externally held head are not protected |
| Full rollback of DB+vault+signer to an earlier consistent state | **Only if** an independent witness holds a later head | External checkpoints are the defence |
| DB admin (SQL) rewrites rows | Yes for signed content | Cannot forge signatures; can delete rows → caught by head cross-check |
| API server compromise | Limited blast radius | Cannot sign outside policy; can still request in-policy appends (e.g. fake INGESTED for a file it controls) → monitor, two-person review for exports |
| Host root / signer compromise (key theft) | **No** (prospectively) | Forged future events are indistinguishable until revocation; past events protected only by earlier external timestamps |
| Colluding operators + vault admin who also control all witnesses | **No** | Independent third-party witness is the only mitigation; not absolute |
| Vault clock manipulation | Partially | Unwitnessed times are flagged; TSA bounds backdating |
| Merkle structure itself | — | Proves set membership/integrity relative to a root; says nothing about who built the root, relevance, or truth |
| Hash collision (SHA-256) | Assumed infeasible | Algorithm agility via identifiers; migration path = new `vdf-*/2` |

## 12. Tamper localization strategy
Granularity is chunk-level. With the stored leaf list, localization needs one sequential read of the artifact plus an O(n) comparison of 32-byte leaves — it does **not** need a network or the Merkle internal nodes. Merkle proofs allow a *remote or partial* verifier to check individual chunks without the whole file. No latency figure (e.g. "14.8 ms") is promised; Phase 1 publishes measured throughput on a named reference machine.
