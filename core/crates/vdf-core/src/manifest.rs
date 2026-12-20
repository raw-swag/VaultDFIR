//! `vdf-manifest/1` builder, artifact verification (V-ART), and chunk localization.

use std::io::Read;

use chrono::Utc;
use ed25519_dalek::{SigningKey, VerifyingKey};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::chunk::{chunk_byte_range, DEFAULT_CHUNK_SIZE};
use crate::envelope::{sign_envelope, verify_envelope, SignedEnvelope, PAYLOAD_TYPE_MANIFEST};
use crate::error::{Result, VdfError};
use crate::hash::sha256_hex;
use crate::merkle::{leaf_hash, merkle_root_from_leaves, serialize_leaves, MERKLE_ALG};

pub const MANIFEST_SPEC: &str = "vdf-manifest/1";

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Digests {
    pub sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ChunkingSpec {
    pub scheme: String,
    pub chunk_size: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct MerkleSpec {
    pub alg: String,
    pub tree_size: usize,
    pub root: String,
    pub leaf_list_sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ArtifactSection {
    pub artifact_id: String,
    pub original_filename: String,
    pub size_bytes: u64,
    pub media_type: String,
    pub digests: Digests,
    pub chunking: ChunkingSpec,
    pub merkle: MerkleSpec,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct ManifestPayload {
    pub spec: String,
    pub manifest_id: String,
    pub case_id: String,
    pub artifact: ArtifactSection,
    pub acquisition: serde_json::Value,
    pub ingest: serde_json::Value,
    pub critical: Vec<String>,
}

/// Output of streaming an artifact through SHA-256 + fixed chunking + Merkle.
#[derive(Debug, Clone)]
pub struct ArtifactDigestSummary {
    pub size_bytes: u64,
    pub sha256: String,
    pub chunk_size: usize,
    pub leaves: Vec<[u8; 32]>,
    pub root: String,
    pub leaf_list_sha256: String,
}

/// Stream a reader once to compute full SHA-256, chunk leaf hashes, Merkle root, and `leaves.bin` hash.
pub fn digest_artifact<R: Read>(
    reader: &mut R,
    chunk_size: usize,
) -> Result<ArtifactDigestSummary> {
    if chunk_size == 0 {
        return Err(VdfError::InvalidManifest(
            "chunk_size must be > 0".to_string(),
        ));
    }
    let mut full_hasher = Sha256::new();
    let mut leaves: Vec<[u8; 32]> = Vec::new();
    let mut total: u64 = 0;
    let mut chunk_buf = vec![0u8; chunk_size];

    loop {
        let mut filled = 0usize;
        while filled < chunk_size {
            let n = reader.read(&mut chunk_buf[filled..])?;
            if n == 0 {
                break;
            }
            filled += n;
        }
        if filled == 0 {
            break;
        }
        full_hasher.update(&chunk_buf[..filled]);
        leaves.push(leaf_hash(&chunk_buf[..filled]));
        total += filled as u64;
    }

    let sha256 = hex::encode(full_hasher.finalize());
    let root = hex::encode(merkle_root_from_leaves(&leaves));
    let leaf_bytes = serialize_leaves(&leaves);
    let leaf_list_sha256 = sha256_hex(&leaf_bytes);

    Ok(ArtifactDigestSummary {
        size_bytes: total,
        sha256,
        chunk_size,
        leaves,
        root,
        leaf_list_sha256,
    })
}

/// Build and sign a `vdf-manifest/1` envelope.
pub fn build_signed_manifest(
    case_id: &str,
    artifact_id: &str,
    manifest_id: &str,
    original_filename: &str,
    media_type: &str,
    summary: &ArtifactDigestSummary,
    signing_key: &SigningKey,
) -> Result<SignedEnvelope> {
    let payload = ManifestPayload {
        spec: MANIFEST_SPEC.to_string(),
        manifest_id: manifest_id.to_string(),
        case_id: case_id.to_string(),
        artifact: ArtifactSection {
            artifact_id: artifact_id.to_string(),
            original_filename: original_filename.to_string(),
            size_bytes: summary.size_bytes,
            media_type: media_type.to_string(),
            digests: Digests {
                sha256: summary.sha256.clone(),
            },
            chunking: ChunkingSpec {
                scheme: "fixed".to_string(),
                chunk_size: summary.chunk_size,
            },
            merkle: MerkleSpec {
                alg: MERKLE_ALG.to_string(),
                tree_size: summary.leaves.len(),
                root: summary.root.clone(),
                leaf_list_sha256: summary.leaf_list_sha256.clone(),
            },
        },
        acquisition: serde_json::json!({ "method": "cli" }),
        ingest: serde_json::json!({
            "ingested_at": Utc::now().format("%Y-%m-%dT%H:%M:%SZ").to_string(),
            "core_version": env!("CARGO_PKG_VERSION")
        }),
        critical: vec![],
    };
    let val = serde_json::to_value(&payload)?;
    sign_envelope(PAYLOAD_TYPE_MANIFEST, val, signing_key)
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct MismatchedChunk {
    pub index: usize,
    pub byte_start: u64,
    pub byte_end: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ArtifactVerificationReport {
    pub passed: bool,
    pub signature_ok: bool,
    pub sha256_ok: bool,
    pub merkle_root_ok: bool,
    pub leaf_list_ok: bool,
    pub expected_sha256: String,
    pub actual_sha256: String,
    pub expected_root: String,
    pub actual_root: String,
    pub mismatched_chunks: Vec<MismatchedChunk>,
}

/// Verify an artifact reader against a signed `vdf-manifest/1` envelope and optional `leaves.bin`.
pub fn verify_artifact<R: Read>(
    reader: &mut R,
    envelope: &SignedEnvelope,
    verifying_key: &VerifyingKey,
    expected_leaves: Option<&[[u8; 32]]>,
) -> Result<ArtifactVerificationReport> {
    let signature_ok = verify_envelope(envelope, PAYLOAD_TYPE_MANIFEST, verifying_key).is_ok();
    let manifest: ManifestPayload = serde_json::from_value(envelope.payload.clone())?;
    if manifest.spec != MANIFEST_SPEC {
        return Err(VdfError::InvalidManifest(format!(
            "unsupported manifest spec: {}",
            manifest.spec
        )));
    }
    let chunk_size = if manifest.artifact.chunking.chunk_size > 0 {
        manifest.artifact.chunking.chunk_size
    } else {
        DEFAULT_CHUNK_SIZE
    };
    let actual = digest_artifact(reader, chunk_size)?;
    let sha256_ok = actual.sha256 == manifest.artifact.digests.sha256;
    let merkle_root_ok = actual.root == manifest.artifact.merkle.root;

    let mut leaf_list_ok = actual.leaf_list_sha256 == manifest.artifact.merkle.leaf_list_sha256;
    let mut mismatched_chunks = Vec::new();
    if let Some(exp_leaves) = expected_leaves {
        let exp_list_sha = sha256_hex(&serialize_leaves(exp_leaves));
        leaf_list_ok = exp_list_sha == manifest.artifact.merkle.leaf_list_sha256;
        let max_len = exp_leaves.len().max(actual.leaves.len());
        let total_for_range = manifest.artifact.size_bytes.max(actual.size_bytes);
        for i in 0..max_len {
            let match_i = match (exp_leaves.get(i), actual.leaves.get(i)) {
                (Some(a), Some(b)) => a == b,
                _ => false,
            };
            if !match_i {
                let (byte_start, byte_end) = chunk_byte_range(i, chunk_size, total_for_range);
                mismatched_chunks.push(MismatchedChunk {
                    index: i,
                    byte_start,
                    byte_end,
                });
            }
        }
    }

    let passed = signature_ok && sha256_ok && merkle_root_ok && leaf_list_ok;
    Ok(ArtifactVerificationReport {
        passed,
        signature_ok,
        sha256_ok,
        merkle_root_ok,
        leaf_list_ok,
        expected_sha256: manifest.artifact.digests.sha256,
        actual_sha256: actual.sha256,
        expected_root: manifest.artifact.merkle.root,
        actual_root: actual.root,
        mismatched_chunks,
    })
}
