"""Append-only custody log per case."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime

GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class CustodyEntry:
    seq: int
    case_id: str
    action: str
    actor_id: str
    evidence_id: str | None
    occurred_at: str
    prev_hash: str
    entry_hash: str


class CustodyLog:
    """Append-only hash-chained custody log."""

    def __init__(self) -> None:
        self._chains: dict[str, list[CustodyEntry]] = {}

    def append(
        self,
        case_id: str,
        action: str,
        actor_id: str,
        evidence_id: str | None = None,
    ) -> CustodyEntry:
        chain = self._chains.setdefault(case_id, [])
        seq = len(chain)
        prev_hash = chain[-1].entry_hash if chain else GENESIS_HASH
        occurred_at = datetime.now(UTC).isoformat()
        payload = json.dumps(
            {
                "seq": seq,
                "case_id": case_id,
                "action": action,
                "actor_id": actor_id,
                "evidence_id": evidence_id,
                "occurred_at": occurred_at,
                "prev_hash": prev_hash,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        entry_hash = hashlib.sha256(payload).hexdigest()
        entry = CustodyEntry(
            seq=seq,
            case_id=case_id,
            action=action,
            actor_id=actor_id,
            evidence_id=evidence_id,
            occurred_at=occurred_at,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
        chain.append(entry)
        return entry

    def list_case(self, case_id: str) -> list[CustodyEntry]:
        return list(self._chains.get(case_id, []))

    def verify_chain(self, case_id: str) -> tuple[bool, str | None]:
        chain = self._chains.get(case_id, [])
        expected_prev = GENESIS_HASH
        for idx, entry in enumerate(chain):
            if entry.seq != idx:
                return False, f"sequence mismatch at index {idx}: got {entry.seq}"
            if entry.prev_hash != expected_prev:
                return False, f"prev_hash mismatch at seq {idx}"
            payload = json.dumps(
                {
                    "seq": entry.seq,
                    "case_id": entry.case_id,
                    "action": entry.action,
                    "actor_id": entry.actor_id,
                    "evidence_id": entry.evidence_id,
                    "occurred_at": entry.occurred_at,
                    "prev_hash": entry.prev_hash,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            expected_hash = hashlib.sha256(payload).hexdigest()
            if entry.entry_hash != expected_hash:
                return False, f"entry_hash mismatch at seq {idx}"
            expected_prev = entry.entry_hash
        return True, None
