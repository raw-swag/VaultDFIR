//! VaultDFIR cryptographic evidence core (`vdf-core`).
//!
//! Phase 0 skeleton: no hashing, chunking, Merkle, canonicalization, signing,
//! manifest, key management, or custody-chain logic is implemented yet.

#[cfg(test)]
mod tests {
    #[test]
    fn crate_builds() {
        assert_eq!(env!("CARGO_PKG_NAME"), "vdf-core");
    }
}
