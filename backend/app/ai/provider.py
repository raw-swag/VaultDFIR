"""Local LLMProvider (Ollama), hardware tiering, and offline model digest verification."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class HardwareTier:
    tier: Literal["T0", "T1", "T2"]
    recommended_model_class: str
    max_context_tokens: int


def detect_hardware_tier(ram_gb: int | None = None, vram_gb: int = 0) -> HardwareTier:
    """Select T0/T1/T2 tier based on available RAM/VRAM (doc 07 §3)."""
    if ram_gb is None:
        ram_gb = 16
    if vram_gb >= 12:
        return HardwareTier("T2", "12-14B instruct Q4_K_M", 16384)
    if ram_gb >= 16 or vram_gb >= 6:
        return HardwareTier("T1", "7-8B instruct Q4_K_M", 8192)
    return HardwareTier("T0", "3-4B instruct Q4", 4096)


def verify_model_digest(gguf_path: Path, expected_sha256: str) -> bool:
    """Verify local GGUF file SHA-256 before registering model."""
    h = hashlib.sha256()
    with gguf_path.open("rb") as fh:
        while chunk := fh.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest().lower() == expected_sha256.lower()


class OllamaProvider:
    """Local Ollama REST adapter (no external network)."""

    def __init__(
        self,
        *,
        model_name: str = "qwen2.5:7b-instruct-q4_K_M",
        model_digest: str = "sha256:local-unverified",
        base_url: str | None = None,
    ) -> None:
        self.model_name = model_name
        self.model_digest = model_digest
        self.runtime = "ollama"
        self._base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        seed: int = 42,
    ) -> str:
        payload = {
            "model": self.model_name,
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature, "seed": seed},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(  # noqa: S310
            f"{self._base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
            body = json.loads(resp.read().decode("utf-8"))
        return str(body.get("message", {}).get("content", ""))
