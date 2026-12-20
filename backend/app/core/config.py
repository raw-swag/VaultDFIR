"""Backend configuration for VaultDFIR."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    vault_root: Path
    environment: str

    @classmethod
    def from_env(cls) -> "Settings":
        root = Path(os.environ.get("VDF_VAULT_ROOT", "./vault_data"))
        env = os.environ.get("VDF_ENV", "dev")
        return cls(vault_root=root, environment=env)
