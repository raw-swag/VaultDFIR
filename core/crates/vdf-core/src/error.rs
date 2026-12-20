//! Explicit error types for `vdf-core`.

use thiserror::Error;

/// Unified error type returned by `vdf-core` operations.
#[derive(Debug, Error)]
pub enum VdfError {
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),

    #[error("JSON error: {0}")]
    Json(#[from] serde_json::Error),

    #[error("hex decode error: {0}")]
    Hex(#[from] hex::FromHexError),

    #[error("canonicalization error: {0}")]
    Canonicalization(String),

    #[error("invalid signature: {0}")]
    InvalidSignature(String),

    #[error("invalid envelope: {0}")]
    InvalidEnvelope(String),

    #[error("invalid proof: {0}")]
    InvalidProof(String),

    #[error("invalid manifest: {0}")]
    InvalidManifest(String),

    #[error("custody chain error: {0}")]
    CustodyChain(String),

    #[error("key error: {0}")]
    Key(String),

    #[error("policy rejected: {0}")]
    PolicyRejected(String),
}

pub type Result<T> = std::result::Result<T, VdfError>;
