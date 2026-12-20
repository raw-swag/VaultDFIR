"""Phase 1 vector and smoke tests for tools/refverify."""

import hashlib
import random

import refverify


def test_sha256_known_vectors() -> None:
    assert (
        refverify.sha256_hex(b"")
        == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    )
    assert (
        refverify.sha256_hex(b"abc")
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_jcs_sorts_keys_and_rejects_floats() -> None:
    assert refverify.to_jcs({"b": 1, "a": {"d": True, "c": 2}}) == b'{"a":{"c":2,"d":true},"b":1}'
    try:
        refverify.to_jcs({"x": 1.5})
        raise AssertionError("expected ValueError for float")
    except ValueError:
        pass


def test_merkle_empty_and_proof_roundtrip() -> None:
    assert refverify.merkle_root_from_leaves([]) == hashlib.sha256(b"").digest()
    rng = random.Random(42)
    for size in range(1, 34):
        leaves = [refverify.leaf_hash(rng.randbytes(16)) for _ in range(size)]
        root = refverify.merkle_root_from_leaves(leaves)
        for idx in range(size):
            proof = refverify.inclusion_proof(leaves, idx)
            assert refverify.verify_inclusion_proof(leaves[idx], idx, size, proof, root)
            assert not refverify.verify_inclusion_proof(
                refverify.leaf_hash(b"tampered"), idx, size, proof, root
            )


def test_pae_matches_dsse_format() -> None:
    assert refverify.pae("text/plain", b"hello") == b"DSSEv1 10 text/plain 5 hello"
