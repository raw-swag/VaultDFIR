"""Write-once evidence vault store (quarantine -> hash -> finalise)."""

import hashlib
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoredEvidence:
    evidence_id: str
    case_id: str
    filename: str
    size_bytes: int
    sha256_hex: str
    vault_path: Path


class VaultStore:
    """Write-once filesystem vault for digital evidence."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._quarantine = root / "quarantine"
        self._vault = root / "vault"
        self._quarantine.mkdir(parents=True, exist_ok=True)
        self._vault.mkdir(parents=True, exist_ok=True)
        self._records: dict[str, StoredEvidence] = {}

    def ingest_bytes(
        self,
        case_id: str,
        filename: str,
        data: bytes,
        expected_sha256: str | None = None,
    ) -> StoredEvidence:
        """Write to quarantine, hash, verify optional client hash, and finalise write-once."""
        evidence_id = f"ev-{secrets.token_hex(8)}"
        safe_name = Path(filename).name or "evidence.bin"
        q_path = self._quarantine / f"{evidence_id}_{safe_name}"
        q_path.write_bytes(data)

        digest = hashlib.sha256(data).hexdigest()
        if expected_sha256 is not None and digest.lower() != expected_sha256.lower():
            q_path.unlink(missing_ok=True)
            raise ValueError(f"client sha256 mismatch: expected {expected_sha256}, got {digest}")

        case_dir = self._vault / case_id
        case_dir.mkdir(parents=True, exist_ok=True)
        final_path = case_dir / f"{evidence_id}_{digest[:16]}_{safe_name}"
        if final_path.exists():
            q_path.unlink(missing_ok=True)
            raise FileExistsError(f"vault object already exists: {final_path}")

        q_path.replace(final_path)
        record = StoredEvidence(
            evidence_id=evidence_id,
            case_id=case_id,
            filename=safe_name,
            size_bytes=len(data),
            sha256_hex=digest,
            vault_path=final_path,
        )
        self._records[evidence_id] = record
        return record

    def get(self, evidence_id: str) -> StoredEvidence | None:
        return self._records.get(evidence_id)

    def list_case(self, case_id: str) -> list[StoredEvidence]:
        return [item for item in self._records.values() if item.case_id == case_id]

    def read_verified_bytes(self, evidence_id: str) -> tuple[StoredEvidence, bytes] | None:
        record = self._records.get(evidence_id)
        if record is None:
            return None
        data = record.vault_path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != record.sha256_hex:
            raise ValueError(f"evidence {evidence_id} failed SHA-256 verification")
        return record, data

    def verify(self, evidence_id: str) -> tuple[bool, str]:
        """Re-hash the stored vault object and compare against recorded SHA-256."""
        record = self._records.get(evidence_id)
        if record is None:
            raise KeyError(evidence_id)
        if not record.vault_path.exists():
            return False, "missing_vault_file"
        actual = hashlib.sha256(record.vault_path.read_bytes()).hexdigest()
        if actual != record.sha256_hex:
            return False, f"sha256_mismatch: expected {record.sha256_hex}, got {actual}"
        return True, "ok"
