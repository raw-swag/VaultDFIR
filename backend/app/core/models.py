"""Domain-model contracts mirroring spec/schemas/ (Phase 1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class EnvelopeSignature:
    keyid: str
    sig: str


@dataclass(frozen=True)
class SignedEnvelope:
    payload: dict[str, Any]
    payload_type: str
    signatures: list[EnvelopeSignature] = field(default_factory=list)


@dataclass(frozen=True)
class MerkleSpec:
    alg: str
    tree_size: int
    root: str
    leaf_list_sha256: str


@dataclass(frozen=True)
class ChunkingSpec:
    scheme: str
    chunk_size: int


@dataclass(frozen=True)
class ArtifactSection:
    artifact_id: str
    original_filename: str
    size_bytes: int
    media_type: str
    digests: dict[str, str]
    chunking: ChunkingSpec
    merkle: MerkleSpec
