//! RFC 6962 / RFC 9162 Merkle Hash Tree (`vdf-merkle-sha256-v1`).
//!
//! Domain-separated leaf and node hashes:
//! - `leaf(d)    = SHA256(0x00 || d)`
//! - `node(l, r) = SHA256(0x01 || l || r)`
//! - `MTH({})    = SHA256("")`
//! - `MTH(D[n])  = node(MTH(D[0:k]), MTH(D[k:n]))` where `k` is the largest power of two < `n`.

use sha2::{Digest, Sha256};

use crate::error::{Result, VdfError};
use crate::hash::sha256_bytes;

pub const MERKLE_ALG: &str = "vdf-merkle-sha256-v1";

/// Compute leaf hash `SHA256(0x00 || data)`.
pub fn leaf_hash(data: &[u8]) -> [u8; 32] {
    let mut hasher = Sha256::new();
    hasher.update([0x00]);
    hasher.update(data);
    hasher.finalize().into()
}

/// Compute internal node hash `SHA256(0x01 || left || right)`.
pub fn node_hash(left: &[u8; 32], right: &[u8; 32]) -> [u8; 32] {
    let mut hasher = Sha256::new();
    hasher.update([0x01]);
    hasher.update(left);
    hasher.update(right);
    hasher.finalize().into()
}

/// Largest power of two strictly less than `n` (requires `n >= 2`).
fn largest_power_of_two_less_than(n: usize) -> usize {
    debug_assert!(n >= 2);
    let mut k = 1usize;
    while k << 1 < n {
        k <<= 1;
    }
    k
}

/// Compute the RFC 9162 Merkle Tree Hash over a slice of pre-computed leaf hashes.
pub fn merkle_root_from_leaves(leaves: &[[u8; 32]]) -> [u8; 32] {
    match leaves.len() {
        0 => sha256_bytes(b""),
        1 => leaves[0],
        n => {
            let k = largest_power_of_two_less_than(n);
            let left = merkle_root_from_leaves(&leaves[..k]);
            let right = merkle_root_from_leaves(&leaves[k..]);
            node_hash(&left, &right)
        }
    }
}

/// Compute leaf-to-root inclusion proof for `leaf_index` in a tree of `leaves`.
pub fn inclusion_proof(leaves: &[[u8; 32]], leaf_index: usize) -> Result<Vec<[u8; 32]>> {
    if leaf_index >= leaves.len() {
        return Err(VdfError::InvalidProof(format!(
            "leaf_index {} out of bounds for tree_size {}",
            leaf_index,
            leaves.len()
        )));
    }
    let mut path = Vec::new();
    collect_proof(leaves, leaf_index, &mut path);
    Ok(path)
}

fn collect_proof(leaves: &[[u8; 32]], index: usize, path: &mut Vec<[u8; 32]>) {
    let n = leaves.len();
    if n <= 1 {
        return;
    }
    let k = largest_power_of_two_less_than(n);
    if index < k {
        collect_proof(&leaves[..k], index, path);
        path.push(merkle_root_from_leaves(&leaves[k..]));
    } else {
        collect_proof(&leaves[k..], index - k, path);
        path.push(merkle_root_from_leaves(&leaves[..k]));
    }
}

/// Verify an RFC 9162 §2.1.3.2 inclusion proof (leaf-to-root order).
pub fn verify_inclusion_proof(
    leaf: &[u8; 32],
    leaf_index: usize,
    tree_size: usize,
    path: &[[u8; 32]],
    expected_root: &[u8; 32],
) -> bool {
    if tree_size == 0 || leaf_index >= tree_size {
        return false;
    }
    let mut fn_ = leaf_index;
    let mut sn = tree_size - 1;
    let mut r = *leaf;

    for p in path {
        if sn == 0 {
            return false;
        }
        if fn_ % 2 == 1 || fn_ == sn {
            r = node_hash(p, &r);
            while fn_ != 0 && fn_.is_multiple_of(2) {
                fn_ >>= 1;
                sn >>= 1;
            }
        } else {
            r = node_hash(&r, p);
        }
        fn_ >>= 1;
        sn >>= 1;
    }

    sn == 0 && r == *expected_root
}

/// Serialize leaf hashes into raw `leaves.bin` bytes (concatenated 32-byte digests).
pub fn serialize_leaves(leaves: &[[u8; 32]]) -> Vec<u8> {
    let mut out = Vec::with_capacity(leaves.len() * 32);
    for l in leaves {
        out.extend_from_slice(l);
    }
    out
}

/// Deserialize raw `leaves.bin` bytes into 32-byte leaf hashes.
pub fn deserialize_leaves(bytes: &[u8]) -> Result<Vec<[u8; 32]>> {
    if !bytes.len().is_multiple_of(32) {
        return Err(VdfError::InvalidManifest(
            "leaves.bin length is not a multiple of 32 bytes".to_string(),
        ));
    }
    let mut out = Vec::with_capacity(bytes.len() / 32);
    for chunk in bytes.as_chunks::<32>().0 {
        let mut h = [0u8; 32];
        h.copy_from_slice(chunk);
        out.push(h);
    }
    Ok(out)
}
