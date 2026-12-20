"""Signer client abstraction for `vdf-signer`."""

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Protocol


class SignerClient(Protocol):
    """Protocol for signing custody/manifest payloads without holding the key in API/worker."""

    def sign_payload(self, payload_type: str, payload: dict[str, object]) -> dict[str, str]: ...


@dataclass(frozen=True)
class LocalDevSignerClient:
    """In-process deterministic signer for local/unit testing (non-production)."""

    key_id: str
    secret: bytes

    def sign_payload(self, payload_type: str, payload: dict[str, object]) -> dict[str, str]:
        canonical = json.dumps(
            {"payload_type": payload_type, "payload": payload},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        sig = hmac.new(self.secret, canonical, hashlib.sha256).hexdigest()
        return {"key_id": self.key_id, "payload_type": payload_type, "signature": sig}
