//! Streaming SHA-256 hashing and lowercase hex helpers.

use std::io::Read;

use sha2::{Digest, Sha256};

use crate::error::Result;

/// Compute SHA-256 over an in-memory byte slice.
pub fn sha256_bytes(data: &[u8]) -> [u8; 32] {
    let mut hasher = Sha256::new();
    hasher.update(data);
    hasher.finalize().into()
}

/// Compute lowercase hex-encoded SHA-256 over an in-memory byte slice.
pub fn sha256_hex(data: &[u8]) -> String {
    hex::encode(sha256_bytes(data))
}

/// Stream a reader and return `(total_bytes, sha256_digest)`.
pub fn sha256_reader<R: Read>(reader: &mut R) -> Result<(u64, [u8; 32])> {
    let mut hasher = Sha256::new();
    let mut buf = [0u8; 64 * 1024];
    let mut total: u64 = 0;
    loop {
        let n = reader.read(&mut buf)?;
        if n == 0 {
            break;
        }
        hasher.update(&buf[..n]);
        total += n as u64;
    }
    Ok((total, hasher.finalize().into()))
}

/// Decode a 64-character lowercase hex string into a 32-byte digest.
pub fn parse_digest_hex(s: &str) -> Result<[u8; 32]> {
    let bytes = hex::decode(s)?;
    if bytes.len() != 32 {
        return Err(crate::error::VdfError::InvalidManifest(format!(
            "expected 32-byte digest, got {} bytes",
            bytes.len()
        )));
    }
    let mut out = [0u8; 32];
    out.copy_from_slice(&bytes);
    Ok(out)
}
