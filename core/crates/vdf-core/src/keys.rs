//! `vdf-key/1` encrypted Ed25519 key files (Argon2id + XChaCha20-Poly1305)
//! and `vdf-keyreg/1` endorsement/revocation payloads.

use argon2::{Algorithm, Argon2, Params, Version};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use chacha20poly1305::{
    aead::{Aead, KeyInit},
    XChaCha20Poly1305, XNonce,
};
use chrono::Utc;
use ed25519_dalek::SigningKey;
use rand::Rng;
use serde::{Deserialize, Serialize};

use crate::envelope::{
    key_id_from_verifying_key, sign_envelope, SignedEnvelope, PAYLOAD_TYPE_KEYREG,
};
use crate::error::{Result, VdfError};

pub const KEY_FILE_SPEC: &str = "vdf-key/1";
pub const KEYREG_SPEC: &str = "vdf-keyreg/1";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EncryptedKeyFile {
    pub spec: String,
    pub keyid: String,
    pub pubkey_hex: String,
    pub dev: bool,
    pub kdf: String,
    pub m_cost_kib: u32,
    pub t_cost: u32,
    pub p_cost: u32,
    pub salt_b64: String,
    pub nonce_b64: String,
    pub ciphertext_b64: String,
}

fn derive_key(
    passphrase: &[u8],
    salt: &[u8],
    m_cost: u32,
    t_cost: u32,
    p_cost: u32,
) -> Result<[u8; 32]> {
    let params = Params::new(m_cost, t_cost, p_cost, Some(32))
        .map_err(|e| VdfError::Key(format!("invalid Argon2id params: {e}")))?;
    let argon2 = Argon2::new(Algorithm::Argon2id, Version::V0x13, params);
    let mut out = [0u8; 32];
    argon2
        .hash_password_into(passphrase, salt, &mut out)
        .map_err(|e| VdfError::Key(format!("Argon2id derive failed: {e}")))?;
    Ok(out)
}

/// Generate a fresh Ed25519 `SigningKey` from OS entropy.
pub fn generate_signing_key() -> SigningKey {
    let mut secret = [0u8; 32];
    rand::rng().fill_bytes(&mut secret);
    SigningKey::from_bytes(&secret)
}

/// Encrypt a `SigningKey` into a `vdf-key/1` structure using Argon2id + XChaCha20-Poly1305.
pub fn encrypt_key_file(
    signing_key: &SigningKey,
    passphrase: &[u8],
    dev: bool,
) -> Result<EncryptedKeyFile> {
    let (m_cost, t_cost, p_cost) = if dev { (16_384, 2, 1) } else { (65_536, 3, 1) };
    let mut salt = [0u8; 16];
    let mut nonce = [0u8; 24];
    rand::rng().fill_bytes(&mut salt);
    rand::rng().fill_bytes(&mut nonce);

    let sym_key = derive_key(passphrase, &salt, m_cost, t_cost, p_cost)?;
    let cipher = XChaCha20Poly1305::new((&sym_key).into());
    let ct = cipher
        .encrypt((&nonce).into(), signing_key.to_bytes().as_ref())
        .map_err(|e| VdfError::Key(format!("encryption failed: {e}")))?;

    let vk = signing_key.verifying_key();
    Ok(EncryptedKeyFile {
        spec: KEY_FILE_SPEC.to_string(),
        keyid: key_id_from_verifying_key(&vk),
        pubkey_hex: hex::encode(vk.as_bytes()),
        dev,
        kdf: "argon2id".to_string(),
        m_cost_kib: m_cost,
        t_cost,
        p_cost,
        salt_b64: URL_SAFE_NO_PAD.encode(salt),
        nonce_b64: URL_SAFE_NO_PAD.encode(nonce),
        ciphertext_b64: URL_SAFE_NO_PAD.encode(ct),
    })
}

/// Decrypt a `vdf-key/1` structure. Refuses dev keys when `allow_dev == false`.
pub fn decrypt_key_file(
    key_file: &EncryptedKeyFile,
    passphrase: &[u8],
    allow_dev: bool,
) -> Result<SigningKey> {
    if key_file.spec != KEY_FILE_SPEC {
        return Err(VdfError::Key(format!(
            "unsupported key spec: {}",
            key_file.spec
        )));
    }
    if key_file.dev && !allow_dev {
        return Err(VdfError::PolicyRejected(
            "dev key refused in production mode (SAT-12)".to_string(),
        ));
    }
    let salt = URL_SAFE_NO_PAD
        .decode(&key_file.salt_b64)
        .map_err(|e| VdfError::Key(format!("bad salt: {e}")))?;
    let nonce = URL_SAFE_NO_PAD
        .decode(&key_file.nonce_b64)
        .map_err(|e| VdfError::Key(format!("bad nonce: {e}")))?;
    let ct = URL_SAFE_NO_PAD
        .decode(&key_file.ciphertext_b64)
        .map_err(|e| VdfError::Key(format!("bad ciphertext: {e}")))?;

    let sym_key = derive_key(
        passphrase,
        &salt,
        key_file.m_cost_kib,
        key_file.t_cost,
        key_file.p_cost,
    )?;
    let cipher = XChaCha20Poly1305::new((&sym_key).into());
    let xnonce = XNonce::try_from(nonce.as_slice())
        .map_err(|_| VdfError::Key("bad nonce length".to_string()))?;
    let pt = cipher.decrypt(&xnonce, ct.as_ref()).map_err(|_| {
        VdfError::Key("decryption failed (wrong passphrase or corrupted key)".to_string())
    })?;
    let arr: [u8; 32] = pt
        .try_into()
        .map_err(|_| VdfError::Key("decrypted key is not 32 bytes".to_string()))?;
    Ok(SigningKey::from_bytes(&arr))
}

/// Sign a `vdf-keyreg/1` ENDORSE entry using the offline ORK.
pub fn endorse_key(ork: &SigningKey, vsk: &SigningKey) -> Result<SignedEnvelope> {
    let vk = vsk.verifying_key();
    let payload = serde_json::json!({
        "spec": KEYREG_SPEC,
        "action": "ENDORSE",
        "key_id": key_id_from_verifying_key(&vk),
        "pubkey": hex::encode(vk.as_bytes()),
        "issued_at": Utc::now().format("%Y-%m-%dT%H:%M:%SZ").to_string(),
    });
    sign_envelope(PAYLOAD_TYPE_KEYREG, payload, ork)
}

/// Sign a `vdf-keyreg/1` REVOKE entry using the offline ORK.
pub fn revoke_key(
    ork: &SigningKey,
    key_id: &str,
    compromise_effective_from: &str,
) -> Result<SignedEnvelope> {
    let payload = serde_json::json!({
        "spec": KEYREG_SPEC,
        "action": "REVOKE",
        "key_id": key_id,
        "compromise_effective_from": compromise_effective_from,
        "issued_at": Utc::now().format("%Y-%m-%dT%H:%M:%SZ").to_string(),
    });
    sign_envelope(PAYLOAD_TYPE_KEYREG, payload, ork)
}
