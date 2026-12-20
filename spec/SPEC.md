# VaultDFIR Normative Format Specification v1

Status: **Phase 1 draft (frozen at IC-1 upon Phase 1 gate pass)**.

Identifiers:
- `vdf-manifest/1`
- `vdf-merkle-sha256-v1`
- `vdf-custody/1`
- `vdf-checkpoint/1`
- `vdf-keyreg/1`
- `vdf-set/1`
- `vdf-package/1`

## 1. Primitives
- **Hash:** SHA-256 (FIPS 180-4). All digests encoded as 64-character lowercase hex.
- **Signature:** pure Ed25519 (RFC 8032). Strict verification (reject non-canonical `S` and small-order keys).
  - `keyid = hex(SHA256(raw_32_byte_public_key))`
  - Signatures encoded as unpadded base64url (RFC 4648 §5).
- **Canonical JSON:** RFC 8785 (JCS).
  - UTF-8 encoded, no insignificant whitespace, object keys sorted lexicographically by UTF-16 code units.
  - Integers only (no floats, no NaN/Infinity); integers `< 2^53`.
  - Timestamps: RFC 3339 UTC with trailing `Z`.
  - Absent optional fields MUST be omitted (no `null`).
  - Unknown top-level keys MUST be rejected for spec-versioned objects.

## 2. Signing Envelope (DSSE-style PAE)
```
PAE(type, body) = "DSSEv1" SP LEN(type) SP type SP LEN(body) SP body
```
where `SP` is ASCII space (`0x20`) and `LEN(x)` is the ASCII decimal byte length of `x`.

Payload types:
- Manifest: `application/vnd.vaultdfir.manifest+json;v=1`
- Custody event: `application/vnd.vaultdfir.custody+json;v=1`
- Checkpoint: `application/vnd.vaultdfir.checkpoint+json;v=1`
- Key registry entry: `application/vnd.vaultdfir.keyreg+json;v=1`
- Evidence set: `application/vnd.vaultdfir.set+json;v=1`

Envelope JSON:
```json
{
  "payload": { "...": "object" },
  "payload_type": "application/vnd.vaultdfir.manifest+json;v=1",
  "signatures": [
    { "keyid": "<64-hex>", "sig": "<base64url-no-pad>" }
  ]
}
```
Signing input is `PAE(payload_type, JCS(payload))`.

## 3. Chunking & Merkle Tree (`vdf-merkle-sha256-v1`)
- Fixed-size chunks, default `chunk_size = 1048576` (1 MiB). Final chunk may be shorter. Empty file has `0` leaves.
- RFC 6962 / RFC 9162 Merkle Hash Tree:
  - `leaf(d)    = SHA256(0x00 || d)`
  - `node(l, r) = SHA256(0x01 || l || r)`
  - `MTH({})    = SHA256("")`
  - `MTH(D[1])  = leaf(D[0])`
  - `MTH(D[n])  = node(MTH(D[0:k]), MTH(D[k:n]))` where `k` is the largest power of two strictly less than `n`.
- `leaves.bin` is the raw concatenation of 32-byte leaf hashes in chunk order.
- `leaf_list_sha256 = hex(SHA256(leaves.bin))`.

## 4. Custody Chain (`vdf-custody/1`)
- Genesis `prev_hash`: `"0" * 64`.
- `seq`: monotonically increasing unsigned integer starting at `0` per `case_id`.
- `event_hash_n = hex(SHA256(PAE(payload_type, JCS(payload_n))))`.
- Event `n` MUST have `prev_hash == event_hash_{n-1}` (or genesis for `n == 0`).
- Vault-level key events use reserved `case_id = "00000000-0000-0000-0000-000000000000"`.

## 5. Key File (`vdf-key/1`)
- Password-encrypted Ed25519 signing key file.
- KDF: Argon2id (`m_cost >= 65536` KiB, `t_cost >= 3`, `p_cost >= 1`), random 16-byte salt.
- AEAD: XChaCha20-Poly1305 with random 24-byte nonce.
- Dev keys carry `"dev": true` and MUST be refused in production mode.
