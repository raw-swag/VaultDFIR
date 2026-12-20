//! Fixed-size chunking helpers (default 1 MiB).

/// Default fixed chunk size: 1 MiB (1,048,576 bytes).
pub const DEFAULT_CHUNK_SIZE: usize = 1_048_576;

/// Compute the byte range `[start, end)` for chunk `index`.
pub fn chunk_byte_range(index: usize, chunk_size: usize, total_size: u64) -> (u64, u64) {
    let start = (index as u64).saturating_mul(chunk_size as u64);
    let end = start.saturating_add(chunk_size as u64).min(total_size);
    (start, end)
}
