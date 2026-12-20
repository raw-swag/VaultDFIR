//! DSSE-style PAE signing envelopes with strict pure Ed25519 verification.

use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::error::{Result, VdfError};
use crate::hash::sha256_hex;
use crate::jcs::to_jcs;

pub const PAYLOAD_TYPE_MANIFEST: &str = "application/vnd.vaultdfir.manifest+json;v=1";
pub const PAYLOAD_TYPE_CUSTODY: &str = "application/vnd.vaultdfir.custody+json;v=1";
pub const PAYLOAD_TYPE_CHECKPOINT: &str = "application/vnd.vaultdfir.checkpoint+json;v=1";
pub const PAYLOAD_TYPE_KEYREG: &str = "application/vnd.vaultdfir.keyreg+json;v=1";
pub const PAYLOAD_TYPE_SET: &str = "application/vnd.vaultdfir.set+json;v=1";

/// Compute `keyid = hex(SHA256(raw 32-byte public key))`.
pub fn key_id_from_verifying_key(vk: &VerifyingKey) -> String {
    sha256_hex(vk.as_bytes())
}

/// Compute DSSEv1 Pre-Authentication Encoding:
/// `PAE(type, body) = "DSSEv1" SP LEN(type) SP type SP LEN(body) SP body`
pub fn pae(payload_type: &str, body: &[u8]) -> Vec<u8> {
    let type_bytes = payload_type.as_bytes();
    let header = format!("DSSEv1 {} ", type_bytes.len());
    let mid = format!(" {} ", body.len());
    let mut out = Vec::with_capacity(header.len() + type_bytes.len() + mid.len() + body.len());
    out.extend_from_slice(header.as_bytes());
    out.extend_from_slice(type_bytes);
    out.extend_from_slice(mid.as_bytes());
    out.extend_from_slice(body);
    out
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct EnvelopeSignature {
    pub keyid: String,
    pub sig: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct SignedEnvelope {
    pub payload: Value,
    pub payload_type: String,
    pub signatures: Vec<EnvelopeSignature>,
}

/// Sign a JSON payload value into a `SignedEnvelope`.
pub fn sign_envelope(
    payload_type: &str,
    payload: Value,
    signing_key: &SigningKey,
) -> Result<SignedEnvelope> {
    let canonical = to_jcs(&payload)?;
    let msg = pae(payload_type, &canonical);
    let sig: Signature = signing_key.sign(&msg);
    let keyid = key_id_from_verifying_key(&signing_key.verifying_key());
    Ok(SignedEnvelope {
        payload,
        payload_type: payload_type.to_string(),
        signatures: vec![EnvelopeSignature {
            keyid,
            sig: URL_SAFE_NO_PAD.encode(sig.to_bytes()),
        }],
    })
}

/// Verify a `SignedEnvelope` strictly using the provided `VerifyingKey` and expected `payload_type`.
pub fn verify_envelope(
    envelope: &SignedEnvelope,
    expected_payload_type: &str,
    verifying_key: &VerifyingKey,
) -> Result<()> {
    if envelope.payload_type != expected_payload_type {
        return Err(VdfError::InvalidEnvelope(format!(
            "payload_type mismatch: expected {}, got {}",
            expected_payload_type, envelope.payload_type
        )));
    }
    if envelope.signatures.is_empty() {
        return Err(VdfError::InvalidEnvelope(
            "envelope has no signatures".to_string(),
        ));
    }
    let expected_keyid = key_id_from_verifying_key(verifying_key);
    let sig_entry = envelope
        .signatures
        .iter()
        .find(|s| s.keyid == expected_keyid)
        .ok_or_else(|| {
            VdfError::InvalidSignature(format!("no signature matching keyid {}", expected_keyid))
        })?;
    let sig_bytes = URL_SAFE_NO_PAD
        .decode(&sig_entry.sig)
        .map_err(|e| VdfError::InvalidSignature(format!("base64url decode failed: {e}")))?;
    let sig = Signature::from_slice(&sig_bytes)
        .map_err(|e| VdfError::InvalidSignature(format!("invalid signature length: {e}")))?;
    let canonical = to_jcs(&envelope.payload)?;
    let msg = pae(&envelope.payload_type, &canonical);
    verifying_key
        .verify_strict(&msg, &sig)
        .map_err(|e| VdfError::InvalidSignature(format!("strict verify failed: {e}")))
}

/// Compute `event_hash = hex(SHA256(PAE(payload_type, JCS(payload))))`.
pub fn envelope_payload_hash(payload_type: &str, payload: &Value) -> Result<String> {
    let canonical = to_jcs(payload)?;
    let msg = pae(payload_type, &canonical);
    Ok(sha256_hex(&msg))
}
