//! VaultDFIR command-line interface (`vdf`).
//!
//! Phase 0 skeleton: supports only `--version`.

use std::env;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--version" || a == "-V") {
        println!("vdf {}", env!("CARGO_PKG_VERSION"));
        return;
    }
    eprintln!(
        "vdf {}: Phase 0 skeleton (no subcommands implemented yet)",
        env!("CARGO_PKG_VERSION")
    );
    std::process::exit(1);
}

#[cfg(test)]
mod tests {
    #[test]
    fn crate_builds() {
        assert_eq!(env!("CARGO_PKG_NAME"), "vdf-cli");
    }
}
