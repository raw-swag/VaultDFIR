"""PostgreSQL-backed repositories for VaultDFIR."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import UTC, datetime
from pathlib import Path

import psycopg

from app.auth.service import Role, User, hash_password, verify_password
from app.cases.service import Case
from app.custody.service import GENESIS_HASH, CustodyEntry
from app.evidence.vault import StoredEvidence, VaultStore


class PgAuthStore:
    """PostgreSQL-backed user store with in-memory session tokens."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._tokens: dict[str, User] = {}

    def has_users(self) -> bool:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM users LIMIT 1")
            return cur.fetchone() is not None

    def create_user(self, user_id: str, username: str, password: str, role: Role) -> User:
        pw_hash = hash_password(password)
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (user_id, username, role, password_hash)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (username) DO NOTHING
                """,
                (user_id, username, role, pw_hash),
            )
            conn.commit()
        return User(user_id=user_id, username=username, role=role, password_hash=pw_hash)

    def login(self, username: str, password: str) -> str | None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT user_id, username, role, password_hash FROM users WHERE username = %s",
                (username,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        user = User(user_id=row[0], username=row[1], role=row[2], password_hash=row[3])
        if not verify_password(password, user.password_hash):
            return None
        token = secrets.token_urlsafe(32)
        self._tokens[token] = user
        return token

    def authenticate(self, token: str) -> User | None:
        return self._tokens.get(token)


class PgCaseStore:
    """PostgreSQL-backed case and membership store."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def create_case(self, case_id: str, title: str, created_by: str) -> Case:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM cases WHERE case_id = %s", (case_id,))
            if cur.fetchone() is not None:
                raise ValueError(f"case {case_id} already exists")
            cur.execute(
                "INSERT INTO cases (case_id, title, created_by) VALUES (%s, %s, %s)",
                (case_id, title, created_by),
            )
            cur.execute(
                "INSERT INTO case_members (case_id, user_id) VALUES (%s, %s)",
                (case_id, created_by),
            )
            conn.commit()
        return Case(case_id=case_id, title=title, created_by=created_by, members={created_by})

    def get_case(self, case_id: str) -> Case | None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT case_id, title, created_by FROM cases WHERE case_id = %s",
                (case_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cur.execute("SELECT user_id FROM case_members WHERE case_id = %s", (case_id,))
            members = {r[0] for r in cur.fetchall()}
        return Case(case_id=row[0], title=row[1], created_by=row[2], members=members)

    def add_member(self, case_id: str, user_id: str) -> None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM cases WHERE case_id = %s", (case_id,))
            if cur.fetchone() is None:
                raise KeyError(case_id)
            cur.execute(
                "INSERT INTO case_members (case_id, user_id) VALUES (%s, %s) "
                "ON CONFLICT DO NOTHING",
                (case_id, user_id),
            )
            conn.commit()

    def is_member(self, case_id: str, user_id: str) -> bool:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM case_members WHERE case_id = %s AND user_id = %s",
                (case_id, user_id),
            )
            return cur.fetchone() is not None

    def list_for_user(self, user_id: str) -> list[Case]:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.case_id, c.title, c.created_by
                FROM cases c
                JOIN case_members m ON c.case_id = m.case_id
                WHERE m.user_id = %s
                ORDER BY c.created_at DESC
                """,
                (user_id,),
            )
            rows = cur.fetchall()
        return [Case(case_id=r[0], title=r[1], created_by=r[2], members={user_id}) for r in rows]


class PgVaultStore(VaultStore):
    """Filesystem write-once vault with PostgreSQL metadata persistence."""

    def __init__(self, root: Path, dsn: str) -> None:
        super().__init__(root)
        self._dsn = dsn

    def ingest_bytes(
        self,
        case_id: str,
        filename: str,
        data: bytes,
        expected_sha256: str | None = None,
    ) -> StoredEvidence:
        record = super().ingest_bytes(case_id, filename, data, expected_sha256)
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO evidence
                    (evidence_id, case_id, filename, size_bytes, sha256_hex, vault_path)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (evidence_id) DO NOTHING
                """,
                (
                    record.evidence_id,
                    record.case_id,
                    record.filename,
                    record.size_bytes,
                    record.sha256_hex,
                    str(record.vault_path),
                ),
            )
            conn.commit()
        return record

    def get(self, evidence_id: str) -> StoredEvidence | None:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT evidence_id, case_id, filename, size_bytes, sha256_hex, vault_path
                FROM evidence WHERE evidence_id = %s
                """,
                (evidence_id,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        return StoredEvidence(
            evidence_id=row[0],
            case_id=row[1],
            filename=row[2],
            size_bytes=int(row[3]),
            sha256_hex=row[4],
            vault_path=Path(row[5]),
        )

    def list_case(self, case_id: str) -> list[StoredEvidence]:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT evidence_id, case_id, filename, size_bytes, sha256_hex, vault_path
                FROM evidence WHERE case_id = %s ORDER BY ingested_at DESC
                """,
                (case_id,),
            )
            rows = cur.fetchall()
        return [
            StoredEvidence(
                evidence_id=r[0],
                case_id=r[1],
                filename=r[2],
                size_bytes=int(r[3]),
                sha256_hex=r[4],
                vault_path=Path(r[5]),
            )
            for r in rows
        ]

    def verify(self, evidence_id: str) -> tuple[bool, str]:
        record = self.get(evidence_id)
        if record is None:
            raise KeyError(evidence_id)
        if not record.vault_path.exists():
            return False, ""
        actual = hashlib.sha256(record.vault_path.read_bytes()).hexdigest()
        return actual == record.sha256_hex, actual

    def read_verified_bytes(self, evidence_id: str) -> tuple[StoredEvidence, bytes] | None:
        record = self.get(evidence_id)
        if record is None:
            return None
        data = record.vault_path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != record.sha256_hex:
            raise ValueError(f"evidence {evidence_id} failed SHA-256 verification")
        return record, data


class PgCustodyLog:
    """PostgreSQL-backed append-only hash-chained custody log."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def append(
        self,
        case_id: str,
        action: str,
        actor_id: str,
        evidence_id: str | None = None,
    ) -> CustodyEntry:
        occurred_at = datetime.now(UTC).isoformat()
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            # Lock the case row to serialize sequence allocation per case
            cur.execute("SELECT 1 FROM cases WHERE case_id = %s FOR UPDATE", (case_id,))
            cur.execute(
                """
                SELECT seq, entry_hash FROM custody_events
                WHERE case_id = %s ORDER BY seq DESC LIMIT 1
                """,
                (case_id,),
            )
            last = cur.fetchone()
            seq = (int(last[0]) + 1) if last is not None else 0
            prev_hash = str(last[1]) if last is not None else GENESIS_HASH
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
            cur.execute(
                """
                INSERT INTO custody_events
                    (seq, case_id, action, actor_id, evidence_id,
                     occurred_at, prev_hash, entry_hash)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (seq, case_id, action, actor_id, evidence_id, occurred_at, prev_hash, entry_hash),
            )
            conn.commit()
        return CustodyEntry(
            seq=seq,
            case_id=case_id,
            action=action,
            actor_id=actor_id,
            evidence_id=evidence_id,
            occurred_at=occurred_at,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )

    def list_case(self, case_id: str) -> list[CustodyEntry]:
        with psycopg.connect(self._dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT seq, case_id, action, actor_id, evidence_id,
                       occurred_at, prev_hash, entry_hash
                FROM custody_events WHERE case_id = %s ORDER BY seq ASC
                """,
                (case_id,),
            )
            rows = cur.fetchall()
        return [
            CustodyEntry(
                seq=int(r[0]),
                case_id=r[1],
                action=r[2],
                actor_id=r[3],
                evidence_id=r[4],
                occurred_at=r[5].isoformat() if hasattr(r[5], "isoformat") else str(r[5]),
                prev_hash=r[6],
                entry_hash=r[7],
            )
            for r in rows
        ]

    def verify_chain(self, case_id: str) -> tuple[bool, str | None]:
        chain = self.list_case(case_id)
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
