//! RFC 8785 JSON Canonicalization Scheme (JCS) subset for VaultDFIR.
//!
//! Enforces:
//! - UTF-8 output with no insignificant whitespace
//! - Object keys sorted by UTF-16 code units
//! - Integers only (no floats) in strict VaultDFIR mode

use serde_json::Value;

use crate::error::{Result, VdfError};

/// Serialize a `serde_json::Value` canonically per RFC 8785 (rejecting floats).
pub fn to_jcs(value: &Value) -> Result<Vec<u8>> {
    let mut out = Vec::new();
    write_value(value, &mut out)?;
    Ok(out)
}

fn write_value(value: &Value, out: &mut Vec<u8>) -> Result<()> {
    match value {
        Value::Null => out.extend_from_slice(b"null"),
        Value::Bool(b) => out.extend_from_slice(if *b { b"true" } else { b"false" }),
        Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                out.extend_from_slice(i.to_string().as_bytes());
            } else if let Some(u) = n.as_u64() {
                out.extend_from_slice(u.to_string().as_bytes());
            } else {
                return Err(VdfError::Canonicalization(
                    "floating-point numbers are forbidden in VaultDFIR JCS".to_string(),
                ));
            }
        }
        Value::String(s) => {
            let encoded = serde_json::to_string(s)?;
            out.extend_from_slice(encoded.as_bytes());
        }
        Value::Array(arr) => {
            out.push(b'[');
            for (i, item) in arr.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                write_value(item, out)?;
            }
            out.push(b']');
        }
        Value::Object(map) => {
            let mut entries: Vec<(&String, &Value)> = map.iter().collect();
            // Sort by UTF-16 code units per RFC 8785 §3.2.3
            entries.sort_by(|(a, _), (b, _)| a.encode_utf16().cmp(b.encode_utf16()));
            out.push(b'{');
            for (i, (k, v)) in entries.into_iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                let key_encoded = serde_json::to_string(k)?;
                out.extend_from_slice(key_encoded.as_bytes());
                out.push(b':');
                write_value(v, out)?;
            }
            out.push(b'}');
        }
    }
    Ok(())
}
