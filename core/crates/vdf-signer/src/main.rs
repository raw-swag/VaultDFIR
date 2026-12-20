//! VaultDFIR policy-enforcing signer daemon (`vdf-signer`).
//!
//! Phase 0 skeleton: supports only `--version`.

use std::env;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--version" || a == "-V") {
        println!("vdf-signer {}", env!("CARGO_PKG_VERSION"));
        return;
    }
    eprintln!(
        "vdf-signer {}: Phase 0 skeleton (no daemon implemented yet)",
        env!("CARGO_PKG_VERSION")
    );
    std::process::exit(1);
}

#[cfg(test)]
mod tests {
    #[test]
    fn crate_builds() {
        assert_eq!(env!("CARGO_PKG_NAME"), "vdf-signer");
    }
}
