"""Authentication, password hashing, and RBAC for VaultDFIR."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Literal

Role = Literal["admin", "investigator", "viewer"]


@dataclass(frozen=True)
class User:
    user_id: str
    username: str
    role: Role
    password_hash: str


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash a password with scrypt and a random 16-byte salt."""
    s = salt or secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=s, n=2**14, r=8, p=1, dklen=32)
    return f"{s.hex()}:{dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Verify a password against a stored scrypt hash in constant time."""
    try:
        salt_hex, dk_hex = stored.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
    except ValueError:
        return False
    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return hmac.compare_digest(actual, expected)


class AuthStore:
    """In-memory user and bearer-token store for Phase 2."""

    def __init__(self) -> None:
        self._users: dict[str, User] = {}
        self._tokens: dict[str, User] = {}

    def create_user(self, user_id: str, username: str, password: str, role: Role) -> User:
        user = User(
            user_id=user_id,
            username=username,
            role=role,
            password_hash=hash_password(password),
        )
        self._users[username] = user
        return user

    def login(self, username: str, password: str) -> str | None:
        user = self._users.get(username)
        if user is None or not verify_password(password, user.password_hash):
            return None
        token = secrets.token_urlsafe(32)
        self._tokens[token] = user
        return token

    def authenticate(self, token: str) -> User | None:
        return self._tokens.get(token)
