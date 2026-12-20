//! VaultDFIR command-line interface (`vdf`).
//!
//! Phase 1 CLI: `keys init`, `ingest`, `verify artifact|chain`, `prove`, `verify-proof`.

use std::env;
use std::fs::{self, File};
use std::io::BufReader;
use std::path::Path;
use std::process;

use vdf_core::custody::{append_custody_event, verify_chain, GENESIS_PREV_HASH};
use vdf_core::envelope::SignedEnvelope;
use vdf_core::keys::{decrypt_key_file, encrypt_key_file, generate_signing_key, EncryptedKeyFile};
use vdf_core::manifest::{build_signed_manifest, digest_artifact, verify_artifact};
use vdf_core::merkle::{inclusion_proof, merkle_root_from_leaves, verify_inclusion_proof};

const CLI_CHUNK_SIZE: usize = 1024 * 1024;

fn flag_value<'a>(args: &'a [String], name: &str) -> Option<&'a str> {
    args.windows(2)
        .find(|w| w[0] == name)
        .map(|w| w[1].as_str())
}

fn has_flag(args: &[String], name: &str) -> bool {
    args.iter().any(|a| a == name)
}

fn encode_leaves(leaves: &[[u8; 32]]) -> Vec<u8> {
    let mut out = Vec::with_capacity(leaves.len() * 32);
    for l in leaves {
        out.extend_from_slice(l);
    }
    out
}

fn decode_leaves(bytes: &[u8]) -> Result<Vec<[u8; 32]>, String> {
    if !bytes.len().is_multiple_of(32) {
        return Err("leaves.bin length must be a multiple of 32".to_string());
    }
    Ok(bytes.as_chunks::<32>().0.to_vec())
}

fn run_keys_init(args: &[String]) -> Result<(), String> {
    let out = flag_value(args, "--out").ok_or("missing --out <path>")?;
    let pass = flag_value(args, "--passphrase").ok_or("missing --passphrase <pass>")?;
    let is_dev = has_flag(args, "--dev");

    let sk = generate_signing_key();
    let kf =
        encrypt_key_file(&sk, pass.as_bytes(), is_dev).map_err(|e| format!("encrypt key: {e}"))?;
    let json = serde_json::to_string_pretty(&kf).map_err(|e| e.to_string())?;
    fs::write(out, json).map_err(|e| format!("write {out}: {e}"))?;
    println!("wrote key to {out}");
    Ok(())
}

fn run_ingest(args: &[String]) -> Result<(), String> {
    let file_path = args.first().ok_or("missing <file>")?;
    let key_path = flag_value(args, "--key").ok_or("missing --key <path>")?;
    let pass = flag_value(args, "--passphrase").ok_or("missing --passphrase <pass>")?;
    let case_id = flag_value(args, "--case").unwrap_or("case-1");
    let out_dir = flag_value(args, "--out-dir").unwrap_or(".");

    let raw_key = fs::read_to_string(key_path).map_err(|e| format!("read key {key_path}: {e}"))?;
    let kf: EncryptedKeyFile =
        serde_json::from_str(&raw_key).map_err(|e| format!("parse key {key_path}: {e}"))?;
    let sk =
        decrypt_key_file(&kf, pass.as_bytes(), false).map_err(|e| format!("decrypt key: {e}"))?;

    let mut reader =
        BufReader::new(File::open(file_path).map_err(|e| format!("open {file_path}: {e}"))?);
    let summary = digest_artifact(&mut reader, CLI_CHUNK_SIZE).map_err(|e| e.to_string())?;

    let artifact_id = Path::new(file_path)
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("artifact.bin");

    let manifest_env = build_signed_manifest(
        artifact_id,
        case_id,
        "2026-12-20T00:00:00Z",
        "application/octet-stream",
        "vsk-local-1",
        &summary,
        &sk,
    )
    .map_err(|e| e.to_string())?;

    let (e0, h0) = append_custody_event(
        case_id,
        "evt-0",
        0,
        GENESIS_PREV_HASH,
        "ARTIFACT_INGESTED",
        serde_json::json!({ "artifact_id": artifact_id }),
        "2026-12-20T00:00:00Z".into(),
        "vsk-local-1".into(),
        &sk,
    )
    .map_err(|e| e.to_string())?;

    let (e1, _h1) = append_custody_event(
        case_id,
        "evt-1",
        1,
        &h0,
        "MANIFEST_SIGNED",
        serde_json::json!({ "artifact_id": artifact_id }),
        "2026-12-20T00:00:01Z".into(),
        "vsk-local-1".into(),
        &sk,
    )
    .map_err(|e| e.to_string())?;

    fs::create_dir_all(out_dir).map_err(|e| format!("mkdir {out_dir}: {e}"))?;
    let out = Path::new(out_dir);
    fs::write(
        out.join("manifest.json"),
        serde_json::to_string_pretty(&manifest_env).map_err(|e| e.to_string())?,
    )
    .map_err(|e| e.to_string())?;
    fs::write(out.join("leaves.bin"), encode_leaves(&summary.leaves)).map_err(|e| e.to_string())?;
    let chain = format!(
        "{}\n{}\n",
        serde_json::to_string(&e0).map_err(|e| e.to_string())?,
        serde_json::to_string(&e1).map_err(|e| e.to_string())?,
    );
    fs::write(out.join("custody.jsonl"), chain).map_err(|e| e.to_string())?;

    println!(
        "ingested {file_path}: sha256={} merkle_root={} chunks={}",
        summary.sha256,
        hex::encode(summary.root),
        summary.leaves.len()
    );
    Ok(())
}

fn run_verify(args: &[String]) -> Result<(), String> {
    let sub = args
        .first()
        .map(String::as_str)
        .ok_or("missing verify subcommand (artifact|chain)")?;
    let rest = &args[1..];
    match sub {
        "artifact" => {
            let file_path = rest.first().ok_or("missing <file>")?;
            let manifest_path =
                flag_value(rest, "--manifest").ok_or("missing --manifest <path>")?;
            let key_path = flag_value(rest, "--key").ok_or("missing --key <path>")?;
            let pass = flag_value(rest, "--passphrase").ok_or("missing --passphrase <pass>")?;
            let leaves_path = flag_value(rest, "--leaves");

            let raw_key = fs::read_to_string(key_path).map_err(|e| format!("read key: {e}"))?;
            let kf: EncryptedKeyFile =
                serde_json::from_str(&raw_key).map_err(|e| format!("parse key: {e}"))?;
            let sk = decrypt_key_file(&kf, pass.as_bytes(), false)
                .map_err(|e| format!("decrypt key: {e}"))?;

            let env: SignedEnvelope = serde_json::from_str(
                &fs::read_to_string(manifest_path).map_err(|e| e.to_string())?,
            )
            .map_err(|e| e.to_string())?;
            let leaves = match leaves_path {
                Some(p) => Some(decode_leaves(&fs::read(p).map_err(|e| e.to_string())?)?),
                None => None,
            };
            let mut reader = BufReader::new(File::open(file_path).map_err(|e| e.to_string())?);
            let report = verify_artifact(&mut reader, &env, &sk.verifying_key(), leaves.as_deref())
                .map_err(|e| e.to_string())?;
            if report.passed {
                println!("PASS: artifact verified");
                Ok(())
            } else {
                Err(format!(
                    "FAIL: mismatched_chunks={:?}",
                    report.mismatched_chunks
                ))
            }
        }
        "chain" => {
            let chain_path = rest.first().ok_or("missing <custody.jsonl>")?;
            let case_id = flag_value(rest, "--case").unwrap_or("case-1");
            let key_path = flag_value(rest, "--key").ok_or("missing --key <path>")?;
            let pass = flag_value(rest, "--passphrase").ok_or("missing --passphrase <pass>")?;

            let raw_key = fs::read_to_string(key_path).map_err(|e| format!("read key: {e}"))?;
            let kf: EncryptedKeyFile =
                serde_json::from_str(&raw_key).map_err(|e| format!("parse key: {e}"))?;
            let sk = decrypt_key_file(&kf, pass.as_bytes(), false)
                .map_err(|e| format!("decrypt key: {e}"))?;

            let raw = fs::read_to_string(chain_path).map_err(|e| e.to_string())?;
            let mut envs = Vec::new();
            for line in raw.lines().filter(|l| !l.trim().is_empty()) {
                envs.push(serde_json::from_str::<SignedEnvelope>(line).map_err(|e| e.to_string())?);
            }
            let report = verify_chain(&envs, case_id, &sk.verifying_key(), None)
                .map_err(|e| e.to_string())?;
            if report.passed {
                println!("PASS: chain verified ({} events)", report.events_checked);
                Ok(())
            } else {
                Err(format!("FAIL: {:?}", report.error))
            }
        }
        other => Err(format!("unknown verify subcommand: {other}")),
    }
}

fn run_prove(args: &[String]) -> Result<(), String> {
    let leaves_path = args.first().ok_or("missing <leaves.bin>")?;
    let idx: usize = flag_value(args, "--index")
        .ok_or("missing --index <n>")?
        .parse()
        .map_err(|_| "invalid --index")?;
    let out = flag_value(args, "--out").ok_or("missing --out <proof.json>")?;

    let leaves = decode_leaves(&fs::read(leaves_path).map_err(|e| e.to_string())?)?;
    let root = merkle_root_from_leaves(&leaves);
    let proof = inclusion_proof(&leaves, idx).map_err(|e| e.to_string())?;
    let obj = serde_json::json!({
        "index": idx,
        "total": leaves.len(),
        "leaf": hex::encode(leaves[idx]),
        "root": hex::encode(root),
        "proof": proof.iter().map(hex::encode).collect::<Vec<_>>(),
    });
    fs::write(
        out,
        serde_json::to_string_pretty(&obj).map_err(|e| e.to_string())?,
    )
    .map_err(|e| e.to_string())?;
    println!("wrote proof for index {idx} to {out}");
    Ok(())
}

fn run_verify_proof(args: &[String]) -> Result<(), String> {
    let proof_path = args.first().ok_or("missing <proof.json>")?;
    let v: serde_json::Value =
        serde_json::from_str(&fs::read_to_string(proof_path).map_err(|e| e.to_string())?)
            .map_err(|e| e.to_string())?;
    let idx = v["index"].as_u64().ok_or("missing index")? as usize;
    let total = v["total"].as_u64().ok_or("missing total")? as usize;
    let leaf_vec =
        hex::decode(v["leaf"].as_str().ok_or("missing leaf")?).map_err(|e| e.to_string())?;
    let root_vec =
        hex::decode(v["root"].as_str().ok_or("missing root")?).map_err(|e| e.to_string())?;
    let leaf: [u8; 32] = leaf_vec.try_into().map_err(|_| "bad leaf len")?;
    let root: [u8; 32] = root_vec.try_into().map_err(|_| "bad root len")?;
    let mut proof = Vec::new();
    for item in v["proof"].as_array().ok_or("missing proof array")? {
        let b: [u8; 32] = hex::decode(item.as_str().ok_or("bad proof hex")?)
            .map_err(|e| e.to_string())?
            .try_into()
            .map_err(|_| "bad proof hash len")?;
        proof.push(b);
    }
    if verify_inclusion_proof(&leaf, idx, total, &proof, &root) {
        println!("PASS: inclusion proof verified");
        Ok(())
    } else {
        Err("FAIL: inclusion proof invalid".to_string())
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 || args[1] == "--version" || args[1] == "-V" {
        println!("vdf {}", env!("CARGO_PKG_VERSION"));
        return;
    }

    let res = match args[1].as_str() {
        "keys" if args.get(2).map(String::as_str) == Some("init") => run_keys_init(&args[3..]),
        "ingest" => run_ingest(&args[2..]),
        "verify" => run_verify(&args[2..]),
        "prove" => run_prove(&args[2..]),
        "verify-proof" => run_verify_proof(&args[2..]),
        other => Err(format!("unknown command: {other}")),
    };

    if let Err(e) = res {
        eprintln!("{e}");
        process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn crate_builds() {
        assert_eq!(env!("CARGO_PKG_NAME"), "vdf-cli");
    }

    #[test]
    fn cli_end_to_end_ingest_verify_prove() {
        let dir = std::env::temp_dir().join("vdf_cli_e2e_test");
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();

        let key_path = dir.join("key.json");
        let data_path = dir.join("test.bin");
        std::fs::write(&data_path, vec![0x42u8; 2048]).unwrap();

        super::run_keys_init(&[
            "--out".into(),
            key_path.to_string_lossy().into(),
            "--passphrase".into(),
            "test-pass".into(),
        ])
        .unwrap();

        super::run_ingest(&[
            data_path.to_string_lossy().into(),
            "--key".into(),
            key_path.to_string_lossy().into(),
            "--passphrase".into(),
            "test-pass".into(),
            "--case".into(),
            "case-e2e".into(),
            "--out-dir".into(),
            dir.to_string_lossy().into(),
        ])
        .unwrap();

        super::run_verify(&[
            "artifact".into(),
            data_path.to_string_lossy().into(),
            "--manifest".into(),
            dir.join("manifest.json").to_string_lossy().into(),
            "--leaves".into(),
            dir.join("leaves.bin").to_string_lossy().into(),
            "--key".into(),
            key_path.to_string_lossy().into(),
            "--passphrase".into(),
            "test-pass".into(),
        ])
        .unwrap();

        super::run_verify(&[
            "chain".into(),
            dir.join("custody.jsonl").to_string_lossy().into(),
            "--case".into(),
            "case-e2e".into(),
            "--key".into(),
            key_path.to_string_lossy().into(),
            "--passphrase".into(),
            "test-pass".into(),
        ])
        .unwrap();

        let proof_path = dir.join("proof.json");
        super::run_prove(&[
            dir.join("leaves.bin").to_string_lossy().into(),
            "--index".into(),
            "0".into(),
            "--out".into(),
            proof_path.to_string_lossy().into(),
        ])
        .unwrap();

        super::run_verify_proof(&[proof_path.to_string_lossy().into()]).unwrap();
        let _ = std::fs::remove_dir_all(&dir);
    }
}
