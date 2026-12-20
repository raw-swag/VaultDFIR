# 12 — Architecture Decision Records

Status values: **Accepted** (all below, as of 2026-12-20). Changes follow CLAUDE.md §Scope-change protocol: issue → alternatives → impact → recommendation → new/updated ADR. Never edit an Accepted ADR silently; supersede it.

| ADR | Title |
|---|---|
| ADR-001 | Modular monolith + worker + signer (no microservices, no broker) |
| ADR-002 | Rust normative integrity core + independent Python reference verifier |
| ADR-003 | Fixed-size 1 MiB chunking; defer FastCDC |
| ADR-004 | SHA-256 primary; BLAKE3 optional later |
| ADR-005 | RFC 6962/9162-style Merkle tree with 0x00/0x01 domain separation |
| ADR-006 | JCS (RFC 8785) canonical JSON + DSSE-style PAE signing envelope |
| ADR-007 | Two-tier keys (offline ORK + online VSK) and a policy-enforcing signer |
| ADR-008 | Per-case hash-chained signed custody events + signed checkpoints; relational DB as index |
| ADR-009 | RFC 3161 and independent witnesses first; no blockchain in MVP |
| ADR-010 | PostgreSQL metadata + content-addressed filesystem artifact store |
| ADR-011 | Postgres-backed job queue (SKIP LOCKED) |
| ADR-012 | EVTX via `evtx` (pyevtx-rs) in a sandboxed subprocess |
| ADR-013 | Ollama behind `LLMProvider`; structured/lexical retrieval; no vector DB in MVP |
| ADR-014 | AI claim validator + abstention as the primary safety control |
| ADR-015 | Single-organization deployment; no multi-tenancy |
| ADR-016 | Server-side sessions + RBAC with case membership; Argon2id |
| ADR-017 | Legal module is a drafting assistant, never a certifier |
| ADR-018 | No endpoint collection agent in MVP; evidence via upload/import |
| ADR-019 | Primary segment: independent DFIR consultants / small IR teams (India); universities as pilot channel |
| ADR-020 | Frontend: React + TypeScript + Vite + Tailwind; TanStack Query/Table/Virtual; Cytoscape.js for graphs (licences verified in Phase 5) |

## ADR-001: Modular monolith + worker + signer (no microservices, no broker)
**Status:** Accepted
- **Context:** Two developers; need local-first Compose deployment.
- **Decision:** FastAPI modular monolith; separate worker process using a Postgres job table; separate signer process; no Kafka/Redis.
- **Alternatives:** Microservices; Celery+Redis; serverless.
- **Consequences:** Fewer moving parts, easy local run; worker/API share code; scale-out limited (acceptable for single-org MVP).
- **Security impact:** Signer separation limits key exposure; monolith means API bugs share a process with business logic (mitigated by no key in API).
- **Reversibility:** Easy: modules already bounded; split later by module.

## ADR-002: Rust normative integrity core + independent Python reference verifier
**Status:** Accepted
- **Context:** Integrity code must be memory-safe, deterministic, distributable as a static verifier, and cross-checkable.
- **Decision:** Rust workspace (`vdf-core`, `vdf-cli`, `vdf-signer`); Python backend invokes `vdf`/signer; `tools/refverify` re-implements verification from the spec.
- **Alternatives:** Pure Python core; Go; Rust via PyO3 bindings.
- **Consequences:** Two implementations expose spec ambiguity; recipients get a static binary; added build complexity and a Rust learning curve for D2. PyO3 rejected to keep language boundary at process level.
- **Security impact:** Positive: memory safety, small trusted base. Risk: subprocess interface must validate all I/O.
- **Reversibility:** Moderate: spec+vectors make reimplementation in another language feasible.

## ADR-003: Fixed-size 1 MiB chunking; defer FastCDC
**Status:** Accepted
- **Context:** Research proposes FastCDC for tamper localization; CDC targets deduplication, not integrity.
- **Decision:** Fixed-size chunks recorded in manifest (`chunking.scheme=fixed`).
- **Alternatives:** FastCDC; whole-file hash only; 4 KiB blocks.
- **Consequences:** Simpler, reproducible boundaries, adequate localization; no dedup of shifted data; 1 MiB leak granularity for chunk disclosure.
- **Security impact:** Neutral; fewer parameters to mis-tune.
- **Reversibility:** Easy: new `chunking.scheme` value + spec minor/major bump.

## ADR-004: SHA-256 primary; BLAKE3 optional later
**Status:** Accepted
- **Context:** Interoperability with legal forms/tools vs throughput.
- **Decision:** SHA-256 for artifact digest and Merkle; BLAKE3 only as optional extra digest after benchmarks justify.
- **Alternatives:** BLAKE3 Merkle (as in research); SHA-3.
- **Consequences:** Max interoperability and hardware acceleration; slightly lower single-thread speed than BLAKE3 on CPUs without SHA extensions.
- **Security impact:** Neutral; algorithm identifiers enable agility.
- **Reversibility:** Easy via `digests{}` + new tree alg id.

## ADR-005: RFC 6962/9162-style Merkle tree with 0x00/0x01 domain separation
**Status:** Accepted
- **Context:** Ad-hoc Merkle pairing risks second-preimage/duplicate-leaf flaws.
- **Decision:** Adopt RFC 9162 hash-tree construction and proof algorithms, id `vdf-merkle-sha256-v1`.
- **Alternatives:** Bitcoin-style duplicate-last-leaf trees; BLAKE3 internal tree; sparse Merkle trees.
- **Consequences:** Standard, well-reviewed, vectors available; supports consistency proofs later.
- **Security impact:** Eliminates known structural pitfalls.
- **Reversibility:** Needs new id for any change.

## ADR-006: JCS (RFC 8785) canonical JSON + DSSE-style PAE signing envelope
**Status:** Accepted
- **Context:** Need deterministic bytes to sign across languages.
- **Decision:** JCS for serialization; PAE `DSSEv1 …` for domain separation; own minimal envelope.
- **Alternatives:** CBOR/COSE; protobuf; plain JSON with sorted keys; full DSSE/in-toto library.
- **Consequences:** Human-readable, easy to verify in any language; JCS number rules constrain schemas (no floats).
- **Security impact:** PAE prevents cross-type signature replay.
- **Reversibility:** Moderate.

## ADR-007: Two-tier keys (offline ORK + online VSK) and a policy-enforcing signer
**Status:** Accepted
- **Context:** Compromise/rotation/revocation must be survivable; API compromise must not allow arbitrary forgery.
- **Decision:** ORK offline endorses/revokes VSKs; VSK in a separate signer process with seq/prev_hash policy and head log; encrypted key file (Argon2id+XChaCha20-Poly1305).
- **Alternatives:** Single key in app config; HSM-only (too heavy for MVP); per-operator keys.
- **Consequences:** More operational steps (ORK custody); stronger blast-radius control. HSM/TPM left as signer backend later.
- **Security impact:** High positive; residual: signer/host compromise, ORK loss.
- **Reversibility:** Moderate: key registry format is versioned.

## ADR-008: Per-case hash-chained signed custody events + signed checkpoints; relational DB as index
**Status:** Accepted
- **Context:** Truncation/rollback detection requires external heads; DB alone untrustworthy.
- **Decision:** Signed envelopes are source of truth; Postgres columns derived; checkpoints at intervals/export; optional TSA.
- **Alternatives:** Global single chain; blockchain ledger; DB-only audit table.
- **Consequences:** Per-case chains export cleanly; vault-level events use reserved chain; verification independent of DB.
- **Security impact:** Detects edits/reorders/deletes; truncation needs witnesses.
- **Reversibility:** Moderate.

## ADR-009: RFC 3161 and independent witnesses first; no blockchain in MVP
**Status:** Accepted
- **Context:** Research says external anchoring needs blockchain/CT logs.
- **Decision:** Optional RFC 3161 TSA over checkpoint digests; org-controlled off-box checkpoint copies; blockchain deferred.
- **Alternatives:** Public blockchain tx; Certificate Transparency log; OpenTimestamps (later optional).
- **Consequences:** Simpler, no wallet/fees; requires network access only for optional TSA; TSA legal standing in India unverified.
- **Security impact:** Only digests leave host; SSRF guard on TSA URL.
- **Reversibility:** Easy: `TimestampAuthority` interface.

## ADR-010: PostgreSQL metadata + content-addressed filesystem artifact store
**Status:** Accepted
- **Context:** Need strong consistency and large binary handling without extra infra.
- **Decision:** Postgres 16+; filesystem `objects/sha256/..` write-once; no MinIO/S3 in MVP.
- **Alternatives:** Store blobs in Postgres LOBs; MinIO/S3; SQLite only.
- **Consequences:** Simple backups/inspection; no object-store licensing concerns; single-host scale limit.
- **Security impact:** FS permissions + volume encryption are required controls.
- **Reversibility:** Easy: storage interface.

## ADR-011: Postgres-backed job queue (SKIP LOCKED)
**Status:** Accepted
- **Context:** Need background ingest/parse/AI jobs without a broker.
- **Decision:** `jobs` table + worker loop.
- **Alternatives:** Celery/Redis, RQ, Dramatiq.
- **Consequences:** One less service; manual retry logic; moderate throughput.
- **Security impact:** Fewer attack surfaces.
- **Reversibility:** Easy.

## ADR-012: EVTX via `evtx` (pyevtx-rs) in a sandboxed subprocess
**Status:** Accepted
- **Context:** Need robust, memory-safe parsing of untrusted EVTX.
- **Decision:** Use Rust `evtx` crate (Apache-2.0/MIT) through Python bindings or `evtx_dump`, run under rlimits/no-network.
- **Alternatives:** python-evtx (pure Python, slower); libevtx (LGPL C); Velociraptor/Plaso as dependency.
- **Consequences:** Fast, safe-Rust parser; limited API (records as XML/JSON; offsets maybe unavailable) — verified in Phase 3.
- **Security impact:** Sandbox reduces parser-bug blast radius.
- **Reversibility:** Easy: `ArtifactParser` interface.

## ADR-013: Ollama behind `LLMProvider`; structured/lexical retrieval; no vector DB in MVP
**Status:** Accepted
- **Context:** Hardware unknown; forensic questions are entity/time-anchored.
- **Decision:** Ollama default, llama.cpp alternate; Postgres FTS + correlation retrieval; pgvector only if evaluation shows need.
- **Alternatives:** vLLM; cloud APIs; FAISS/Qdrant from day one; ForensicLLM dependency.
- **Consequences:** Deterministic, explainable retrieval; weaker for vague free-text questions (measured in E-1).
- **Security impact:** No external calls; model digest pinned.
- **Reversibility:** Easy.

## ADR-014: AI claim validator + abstention as the primary safety control
**Status:** Accepted
- **Context:** RAG and prompting do not eliminate hallucination.
- **Decision:** Programmatic citation/field/timestamp checks; categorical evidence strength; analyst verification gate.
- **Alternatives:** Trust model self-reported confidence; LLM-as-judge; post-hoc disclaimers.
- **Consequences:** Rejects valid-but-unquotable paraphrase sometimes (lower recall) — accepted.
- **Security impact:** Strong against fabricated IDs/values; residual misleading-but-cited summaries.
- **Reversibility:** Easy to tune rules.

## ADR-015: Single-organization deployment; no multi-tenancy
**Status:** Accepted
- **Context:** Directive and feasibility; research proposes multi-tenant SaaS.
- **Decision:** One org per deployment; case-level isolation via RBAC.
- **Alternatives:** Schema-per-tenant; row-level multi-tenancy.
- **Consequences:** Much simpler security model; SaaS later is a re-architecture risk, mitigated by tenant-free identifiers and modular boundaries.
- **Security impact:** Smaller blast radius per install.
- **Reversibility:** Hard-ish: would need tenant column + isolation work.

## ADR-016: Server-side sessions + RBAC with case membership; Argon2id
**Status:** Accepted
- **Context:** Need revocation and CSRF-safe browser auth.
- **Decision:** Opaque session tokens (hashed in DB), SameSite=Strict, CSRF token, scoped API tokens.
- **Alternatives:** JWT access tokens; OAuth/OIDC (later optional).
- **Consequences:** Simple revocation; stateful; OIDC integration deferred.
- **Security impact:** Reduced token-theft impact vs long-lived JWTs.
- **Reversibility:** Easy to add OIDC.

## ADR-017: Legal module is a drafting assistant, never a certifier
**Status:** Accepted
- **Context:** BSA §63(4) Schedule needs human Part A/Part B signatories; research proposes zero-click eSigned certificates.
- **Decision:** Generate DRAFT annexes (hashes, metadata, custody summary) with blank signature blocks; CERT-In drafts for human submission; counsel review gate.
- **Alternatives:** Automated certificate generation/e-signing.
- **Consequences:** Slower perceived value; avoids misrepresentation/legal risk.
- **Security impact:** Prevents impersonation/unauthorised signing.
- **Reversibility:** Easy to extend later with explicit authorisation workflows.

## ADR-018: No endpoint collection agent in MVP; evidence via upload/import
**Status:** Accepted
- **Context:** Directive defers agents; research roadmap puts Rust agent first.
- **Decision:** Controlled uploads and lab-generated artifacts; adapters for Velociraptor/KAPE later.
- **Alternatives:** Build Rust collector for EVTX/MFT/RAM.
- **Consequences:** Collection provenance remains operator-claimed in MVP; documented.
- **Security impact:** Avoids high-risk endpoint code.
- **Reversibility:** Easy: collector can sign its own manifests later.

## ADR-019: Primary segment: independent DFIR consultants / small IR teams (India); universities as pilot channel
**Status:** Accepted
- **Context:** Need a reachable, high-need segment; police not accessible.
- **Decision:** See charter §3; validate via discovery plan.
- **Alternatives:** University IT as primary; MSSP; police.
- **Consequences:** Better problem fit; slightly harder access.
- **Security impact:** N/A.
- **Reversibility:** Easy: positioning only.

## ADR-020: Frontend: React + TypeScript + Vite + Tailwind; TanStack Query/Table/Virtual; Cytoscape.js for graphs (licences verified in Phase 5)
**Status:** Accepted
- **Context:** Directive prescribes React/TS/Tailwind; large timelines need virtualisation.
- **Decision:** As stated; evidence strings always rendered as text.
- **Alternatives:** Next.js SSR; Vue; D3-only graphs.
- **Consequences:** SPA served behind the same origin; no SSR complexity.
- **Security impact:** XSS controls per doc 09.
- **Reversibility:** Easy.
