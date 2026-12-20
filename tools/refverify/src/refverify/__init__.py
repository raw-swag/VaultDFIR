"""Independent pure-Python reference verifier for VaultDFIR (built from spec/SPEC.md).

Implements SHA-256, fixed chunking, RFC 9162 Merkle trees (`vdf-merkle-sha256-v1`),
RFC 8785 JCS canonicalization (integer-only VaultDFIR subset), and DSSEv1 PAE.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

MERKLE_ALG = "vdf-merkle-sha256-v1"
GENESIS_PREV_HASH = "0" * 64
PAYLOAD_TYPE_MANIFEST = "application/vnd.vaultdfir.manifest+json;v=1"
PAYLOAD_TYPE_CUSTODY = "application/vnd.vaultdfir.custody+json;v=1"
PAYLOAD_TYPE_CHECKPOINT = "application/vnd.vaultdfir.checkpoint+json;v=1"
PAYLOAD_TYPE_KEYREG = "application/vnd.vaultdfir.keyreg+json;v=1"


def sha256_bytes(data: bytes) -> bytes:
    """Return raw 32-byte SHA-256 digest."""
    return hashlib.sha256(data).digest()


def sha256_hex(data: bytes) -> str:
    """Return lowercase 64-char hex SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()


def leaf_hash(data: bytes) -> bytes:
    """RFC 9162 leaf hash: SHA256(0x00 || data)."""
    return hashlib.sha256(b"\x00" + data).digest()


def node_hash(left: bytes, right: bytes) -> bytes:
    """RFC 9162 node hash: SHA256(0x01 || left || right)."""
    return hashlib.sha256(b"\x01" + left + right).digest()


def _largest_power_of_two_less_than(n: int) -> int:
    k = 1
    while (k << 1) < n:
        k <<= 1
    return k


def merkle_root_from_leaves(leaves: list[bytes]) -> bytes:
    """Compute RFC 9162 Merkle Tree Hash over leaf digests."""
    n = len(leaves)
    if n == 0:
        return hashlib.sha256(b"").digest()
    if n == 1:
        return leaves[0]
    k = _largest_power_of_two_less_than(n)
    return node_hash(
        merkle_root_from_leaves(leaves[:k]),
        merkle_root_from_leaves(leaves[k:]),
    )


def inclusion_proof(leaves: list[bytes], leaf_index: int) -> list[bytes]:
    """Compute leaf-to-root RFC 9162 inclusion proof."""
    if leaf_index < 0 or leaf_index >= len(leaves):
        raise ValueError(f"leaf_index {leaf_index} out of bounds for tree_size {len(leaves)}")
    path: list[bytes] = []

    def _collect(sub: list[bytes], idx: int) -> None:
        n = len(sub)
        if n <= 1:
            return
        k = _largest_power_of_two_less_than(n)
        if idx < k:
            _collect(sub[:k], idx)
            path.append(merkle_root_from_leaves(sub[k:]))
        else:
            _collect(sub[k:], idx - k)
            path.append(merkle_root_from_leaves(sub[:k]))

    _collect(leaves, leaf_index)
    return path


def verify_inclusion_proof(
    leaf: bytes,
    leaf_index: int,
    tree_size: int,
    path: list[bytes],
    expected_root: bytes,
) -> bool:
    """Verify an RFC 9162 §2.1.3.2 inclusion proof (leaf-to-root order)."""
    if tree_size == 0 or leaf_index < 0 or leaf_index >= tree_size:
        return False
    fn = leaf_index
    sn = tree_size - 1
    r = leaf
    for p in path:
        if sn == 0:
            return False
        if fn % 2 == 1 or fn == sn:
            r = node_hash(p, r)
            while fn != 0 and fn % 2 == 0:
                fn >>= 1
                sn >>= 1
        else:
            r = node_hash(r, p)
        fn >>= 1
        sn >>= 1
    return sn == 0 and r == expected_root


def to_jcs(value: Any) -> bytes:
    """Serialize JSON canonically per RFC 8785 (integer-only VaultDFIR subset)."""
    if value is None:
        return b"null"
    if isinstance(value, bool):
        return b"true" if value else b"false"
    if isinstance(value, int):
        return str(value).encode("utf-8")
    if isinstance(value, float):
        raise ValueError("floating-point numbers are forbidden in VaultDFIR JCS")
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False).encode("utf-8")
    if isinstance(value, list):
        return b"[" + b",".join(to_jcs(item) for item in value) + b"]"
    if isinstance(value, dict):
        items = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        encoded = [
            json.dumps(k, ensure_ascii=False).encode("utf-8") + b":" + to_jcs(v)
            for k, v in items
        ]
        return b"{" + b",".join(encoded) + b"}"
    raise TypeError(f"unsupported type for JCS: {type(value).__name__}")


def pae(payload_type: str, body: bytes) -> bytes:
    """DSSEv1 Pre-Authentication Encoding."""
    tb = payload_type.encode("utf-8")
    return f"DSSEv1 {len(tb)} ".encode("ascii") + tb + f" {len(body)} ".encode("ascii") + body


def envelope_payload_hash(payload_type: str, payload: dict[str, Any]) -> str:
    """Compute hex(SHA256(PAE(payload_type, JCS(payload))))."""
    return sha256_hex(pae(payload_type, to_jcs(payload)))
