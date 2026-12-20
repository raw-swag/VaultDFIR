//! VaultDFIR cryptographic evidence core (`vdf-core`).
//!
//! Provides streaming SHA-256, fixed-size chunking, RFC 9162 Merkle trees,
//! RFC 8785 JCS canonicalization, DSSE-style PAE envelopes with strict Ed25519
//! verification, `vdf-manifest/1`, `vdf-custody/1`, `vdf-checkpoint/1`, and
//! `vdf-key/1` encrypted key management.

pub mod chunk;
pub mod custody;
pub mod envelope;
pub mod error;
pub mod hash;
pub mod jcs;
pub mod keys;
pub mod manifest;
pub mod merkle;

pub use error::{Result, VdfError};

#[cfg(test)]
mod tests {
    use std::io::Cursor;

    use crate::custody::{append_custody_event, verify_chain, GENESIS_PREV_HASH};
    use crate::envelope::{
        sign_envelope, verify_envelope, PAYLOAD_TYPE_CUSTODY, PAYLOAD_TYPE_MANIFEST,
    };
    use crate::hash::sha256_hex;
    use crate::jcs::to_jcs;
    use crate::keys::{decrypt_key_file, encrypt_key_file, generate_signing_key};
    use crate::manifest::{build_signed_manifest, digest_artifact, verify_artifact};
    use crate::merkle::{
        inclusion_proof, leaf_hash, merkle_root_from_leaves, verify_inclusion_proof,
    };
    use proptest::prelude::*;

    #[test]
    fn crate_builds() {
        assert_eq!(env!("CARGO_PKG_NAME"), "vdf-core");
    }

    #[test]
    fn sha256_known_vector() {
        assert_eq!(
            sha256_hex(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }

    #[test]
    fn jcs_sorts_keys_and_rejects_floats() {
        let v: serde_json::Value = serde_json::json!({"b": 1, "a": {"d": true, "c": 2}});
        let out = String::from_utf8(to_jcs(&v).unwrap()).unwrap();
        assert_eq!(out, r#"{"a":{"c":2,"d":true},"b":1}"#);

        let f: serde_json::Value = serde_json::json!({"x": 1.5});
        assert!(to_jcs(&f).is_err());
    }

    #[test]
    fn merkle_empty_and_proof_roundtrip() {
        let empty = merkle_root_from_leaves(&[]);
        assert_eq!(
            hex::encode(empty),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        let leaves: Vec<[u8; 32]> = (0..7u8).map(|i| leaf_hash(&[i])).collect();
        let root = merkle_root_from_leaves(&leaves);
        for i in 0..leaves.len() {
            let proof = inclusion_proof(&leaves, i).unwrap();
            assert!(verify_inclusion_proof(
                &leaves[i],
                i,
                leaves.len(),
                &proof,
                &root
            ));
            assert!(!verify_inclusion_proof(
                &leaf_hash(&[99]),
                i,
                leaves.len(),
                &proof,
                &root
            ));
        }
    }

    #[test]
    fn manifest_ingest_verify_and_localize_tamper() {
        let sk = generate_signing_key();
        let vk = sk.verifying_key();
        let data = vec![0x41u8; 3000];
        let mut cursor = Cursor::new(&data);
        let summary = digest_artifact(&mut cursor, 1024).unwrap();
        let env = build_signed_manifest(
            "case-1",
            "art-1",
            "man-1",
            "sample.bin",
            "application/octet-stream",
            &summary,
            &sk,
        )
        .unwrap();

        let ok =
            verify_artifact(&mut Cursor::new(&data), &env, &vk, Some(&summary.leaves)).unwrap();
        assert!(ok.passed);
        assert!(ok.mismatched_chunks.is_empty());

        // Flip 1 byte in chunk 1 (middle) — T-02
        let mut tampered = data.clone();
        tampered[1500] ^= 0x01;
        let bad = verify_artifact(
            &mut Cursor::new(&tampered),
            &env,
            &vk,
            Some(&summary.leaves),
        )
        .unwrap();
        assert!(!bad.passed);
        assert_eq!(bad.mismatched_chunks.len(), 1);
        assert_eq!(bad.mismatched_chunks[0].index, 1);
    }

    #[test]
    fn envelope_rejects_type_replay_t14() {
        let sk = generate_signing_key();
        let env = sign_envelope(PAYLOAD_TYPE_MANIFEST, serde_json::json!({"a": 1}), &sk).unwrap();
        assert!(verify_envelope(&env, PAYLOAD_TYPE_CUSTODY, &sk.verifying_key()).is_err());
    }

    #[test]
    fn custody_chain_and_t16_warning() {
        let sk = generate_signing_key();
        let (e0, h0) = append_custody_event(
            "case-1",
            "evt-0",
            0,
            GENESIS_PREV_HASH,
            "CASE_CREATED",
            serde_json::json!({"user_id": "u1"}),
            serde_json::json!({}),
            serde_json::json!({}),
            &sk,
        )
        .unwrap();
        let (e1, h1) = append_custody_event(
            "case-1",
            "evt-1",
            1,
            &h0,
            "ARTIFACT_INGESTED",
            serde_json::json!({"user_id": "u1"}),
            serde_json::json!({"artifact_id": "art-1"}),
            serde_json::json!({}),
            &sk,
        )
        .unwrap();

        let rep = verify_chain(
            &[e0.clone(), e1.clone()],
            "case-1",
            &sk.verifying_key(),
            Some((1, &h1)),
        )
        .unwrap();
        assert!(rep.passed);
        assert!(rep.warnings.is_empty());

        // T-16: truncated tail without external head -> PASS with warning
        let t16 = verify_chain(&[e0], "case-1", &sk.verifying_key(), None).unwrap();
        assert!(t16.passed);
        assert!(!t16.warnings.is_empty());

        // Wrong case replay -> T-13
        let t13 = verify_chain(&[e1], "case-other", &sk.verifying_key(), None).unwrap();
        assert!(!t13.passed);
    }

    #[test]
    fn key_file_roundtrip_and_sat12_dev_refused() {
        let sk = generate_signing_key();
        let kf = encrypt_key_file(&sk, b"test-pass", true).unwrap();
        let dec = decrypt_key_file(&kf, b"test-pass", true).unwrap();
        assert_eq!(dec.to_bytes(), sk.to_bytes());
        assert!(decrypt_key_file(&kf, b"test-pass", false).is_err());
        assert!(decrypt_key_file(&kf, b"wrong", true).is_err());
    }

    proptest! {
        #[test]
        fn merkle_proof_holds_for_random_sizes(size in 1usize..40) {
            let leaves: Vec<[u8; 32]> = (0..size).map(|i| leaf_hash(&i.to_le_bytes())).collect();
            let root = merkle_root_from_leaves(&leaves);
            for i in 0..size {
                let proof = inclusion_proof(&leaves, i).unwrap();
                prop_assert!(verify_inclusion_proof(&leaves[i], i, size, &proof, &root));
            }
        }
    }
}
