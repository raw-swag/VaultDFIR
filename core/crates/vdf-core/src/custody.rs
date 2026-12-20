//! `vdf-custody/1` hash-chained custody events, checkpoints, and V-CHAIN verification.

use chrono::Utc;
use ed25519_dalek::{SigningKey, VerifyingKey};
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::envelope::{
    envelope_payload_hash, key_id_from_verifying_key, sign_envelope, verify_envelope,
    SignedEnvelope, PAYLOAD_TYPE_CHECKPOINT, PAYLOAD_TYPE_CUSTODY,
};
use crate::error::{Result, VdfError};

pub const CUSTODY_SPEC: &str = "vdf-custody/1";
pub const CHECKPOINT_SPEC: &str = "vdf-checkpoint/1";
pub const GENESIS_PREV_HASH: &str =
    "0000000000000000000000000000000000000000000000000000000000000000";

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct CustodyPayload {
    pub spec: String,
    pub event_id: String,
    pub case_id: String,
    pub seq: u64,
    pub prev_hash: String,
    pub event_type: String,
    pub occurred_at: String,
    pub actor: Value,
    pub subject: Value,
    pub data: Value,
    pub tool: Value,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct CheckpointPayload {
    pub spec: String,
    pub case_id: String,
    pub seq: u64,
    pub head_hash: String,
    pub issued_at: String,
    pub key_id: String,
}

/// Build and sign a custody event envelope. Returns `(envelope, event_hash)`.
#[allow(clippy::too_many_arguments)]
pub fn append_custody_event(
    case_id: &str,
    event_id: &str,
    seq: u64,
    prev_hash: &str,
    event_type: &str,
    actor: Value,
    subject: Value,
    data: Value,
    signing_key: &SigningKey,
) -> Result<(SignedEnvelope, String)> {
    let payload = CustodyPayload {
        spec: CUSTODY_SPEC.to_string(),
        event_id: event_id.to_string(),
        case_id: case_id.to_string(),
        seq,
        prev_hash: prev_hash.to_string(),
        event_type: event_type.to_string(),
        occurred_at: Utc::now().format("%Y-%m-%dT%H:%M:%SZ").to_string(),
        actor,
        subject,
        data,
        tool: serde_json::json!({
            "core_version": env!("CARGO_PKG_VERSION"),
            "parser_versions": {}
        }),
    };
    let val = serde_json::to_value(&payload)?;
    let event_hash = envelope_payload_hash(PAYLOAD_TYPE_CUSTODY, &val)?;
    let env = sign_envelope(PAYLOAD_TYPE_CUSTODY, val, signing_key)?;
    Ok((env, event_hash))
}

/// Build and sign a `vdf-checkpoint/1` envelope over a chain head.
pub fn issue_checkpoint(
    case_id: &str,
    seq: u64,
    head_hash: &str,
    signing_key: &SigningKey,
) -> Result<SignedEnvelope> {
    let payload = CheckpointPayload {
        spec: CHECKPOINT_SPEC.to_string(),
        case_id: case_id.to_string(),
        seq,
        head_hash: head_hash.to_string(),
        issued_at: Utc::now().format("%Y-%m-%dT%H:%M:%SZ").to_string(),
        key_id: key_id_from_verifying_key(&signing_key.verifying_key()),
    };
    let val = serde_json::to_value(&payload)?;
    sign_envelope(PAYLOAD_TYPE_CHECKPOINT, val, signing_key)
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ChainVerificationReport {
    pub passed: bool,
    pub events_checked: usize,
    pub head_seq: Option<u64>,
    pub head_hash: Option<String>,
    pub warnings: Vec<String>,
    pub error: Option<String>,
}

/// Verify a custody chain (V-CHAIN) against a `VerifyingKey` and optional expected head.
pub fn verify_chain(
    envelopes: &[SignedEnvelope],
    expected_case_id: &str,
    verifying_key: &VerifyingKey,
    expected_head: Option<(u64, &str)>,
) -> Result<ChainVerificationReport> {
    let mut warnings = Vec::new();
    let mut prev_hash = GENESIS_PREV_HASH.to_string();
    let mut prev_time: Option<String> = None;

    for (idx, env) in envelopes.iter().enumerate() {
        if let Err(e) = verify_envelope(env, PAYLOAD_TYPE_CUSTODY, verifying_key) {
            return Ok(ChainVerificationReport {
                passed: false,
                events_checked: idx,
                head_seq: if idx == 0 {
                    None
                } else {
                    Some((idx - 1) as u64)
                },
                head_hash: Some(prev_hash.clone()),
                warnings,
                error: Some(format!("event #{idx}: {e}")),
            });
        }
        let payload: CustodyPayload = serde_json::from_value(env.payload.clone())?;
        if payload.spec != CUSTODY_SPEC {
            return Err(VdfError::CustodyChain(format!(
                "event #{idx}: unexpected spec {}",
                payload.spec
            )));
        }
        if payload.case_id != expected_case_id {
            return Ok(ChainVerificationReport {
                passed: false,
                events_checked: idx,
                head_seq: if idx == 0 {
                    None
                } else {
                    Some((idx - 1) as u64)
                },
                head_hash: Some(prev_hash.clone()),
                warnings,
                error: Some(format!(
                    "event #{idx}: case_id mismatch (expected {expected_case_id}, got {})",
                    payload.case_id
                )),
            });
        }
        if payload.seq != idx as u64 {
            return Ok(ChainVerificationReport {
                passed: false,
                events_checked: idx,
                head_seq: if idx == 0 {
                    None
                } else {
                    Some((idx - 1) as u64)
                },
                head_hash: Some(prev_hash.clone()),
                warnings,
                error: Some(format!(
                    "event #{idx}: seq mismatch (expected {idx}, got {})",
                    payload.seq
                )),
            });
        }
        if payload.prev_hash != prev_hash {
            return Ok(ChainVerificationReport {
                passed: false,
                events_checked: idx,
                head_seq: if idx == 0 {
                    None
                } else {
                    Some((idx - 1) as u64)
                },
                head_hash: Some(prev_hash.clone()),
                warnings,
                error: Some(format!(
                    "event #{idx}: prev_hash mismatch (expected {prev_hash}, got {})",
                    payload.prev_hash
                )),
            });
        }
        if let Some(ref pt) = prev_time {
            if payload.occurred_at < *pt {
                warnings.push(format!(
                    "event #{idx}: non-monotonic occurred_at ({} < {})",
                    payload.occurred_at, pt
                ));
            }
        }
        prev_time = Some(payload.occurred_at.clone());
        prev_hash = envelope_payload_hash(PAYLOAD_TYPE_CUSTODY, &env.payload)?;
    }

    let head_seq = if envelopes.is_empty() {
        None
    } else {
        Some((envelopes.len() - 1) as u64)
    };

    if let Some((exp_seq, exp_hash)) = expected_head {
        match head_seq {
            Some(s) if s == exp_seq && prev_hash == exp_hash => {}
            _ => {
                return Ok(ChainVerificationReport {
                    passed: false,
                    events_checked: envelopes.len(),
                    head_seq,
                    head_hash: Some(prev_hash.clone()),
                    warnings,
                    error: Some(format!("head mismatch: expected ({exp_seq}, {exp_hash})")),
                });
            }
        }
    } else if !envelopes.is_empty() {
        warnings.push(
            "no external head supplied: tail truncation cannot be detected (T-16)".to_string(),
        );
    }

    Ok(ChainVerificationReport {
        passed: true,
        events_checked: envelopes.len(),
        head_seq,
        head_hash: if envelopes.is_empty() {
            None
        } else {
            Some(prev_hash)
        },
        warnings,
        error: None,
    })
}
