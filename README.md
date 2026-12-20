<div align="center">

```text
██╗   ██╗ █████╗ ██╗   ██╗██╗  ████████╗██████╗ ███████╗██╗██████╗
██║   ██║██╔══██╗██║   ██║██║  ╚══██╔══╝██╔══██╗██╔════╝██║██╔══██╗
██║   ██║███████║██║   ██║██║     ██║   ██║  ██║█████╗  ██║██████╔╝
╚██╗ ██╔╝██╔══██║██║   ██║██║     ██║   ██║  ██║██╔══╝  ██║██╔══██╗
 ╚████╔╝ ██║  ██║╚██████╔╝███████╗██║   ██████╔╝██║     ██║██║  ██║
  ╚═══╝  ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝   ╚═════╝ ╚═╝     ╚═╝╚═╝  ╚═╝
```

# VaultDFIR

### *Every finding traceable. Every investigation reproducible.*

**Local-first Digital Evidence Integrity & AI-Assisted Investigation Workbench**

[![Phase](https://img.shields.io/badge/Phase-0%20Complete%20%7C%20Phase%201%20Not%20Started-0ea5e9?style=flat-square)](docs/11-IMPLEMENTATION-ROADMAP.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-1e293b?style=flat-square)](LICENSE)
[![Core: Rust](https://img.shields.io/badge/Core-Rust%20(Planned)-0f172a?style=flat-square&logo=rust)](core/)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2F%20Python%203.12%20(Planned)-0f172a?style=flat-square&logo=python)](backend/)
[![Frontend: React 19](https://img.shields.io/badge/Frontend-React%2019%20%2B%20TS-0284c7?style=flat-square&logo=react)](frontend/)

[Architecture](docs/03-SYSTEM-ARCHITECTURE.md) · [Cryptographic Design](docs/04-CRYPTOGRAPHIC-ARCHITECTURE.md) · [Forensic Pipeline](docs/06-FORENSIC-PIPELINE.md) · [Local AI Architecture](docs/07-LOCAL-AI-ARCHITECTURE.md) · [Roadmap](docs/11-IMPLEMENTATION-ROADMAP.md)

</div>

---

**VaultDFIR** is a self-hosted, single-organization **Digital Forensics and Incident Response (DFIR)** workbench built for **digital evidence integrity**, verifiable **chain of custody**, and **reproducible forensic investigations**. It ingests digital evidence, preserves and proves its cryptographic integrity, parses it deterministically into searchable multi-source timelines, and assists analysts with **Local AI** to produce **source-grounded findings**. Every finding resolves to original records, and every export can be independently verified by a third party without trusting the VaultDFIR interface.

> [!NOTE]
> **Project Maturity:** VaultDFIR is currently at **Phase 0 Complete** (architecture, specifications, repository skeleton, and frontend bootstrap verified). The Rust cryptographic core, backend services, and AI pipeline are **planned** and not yet implemented. See [Current Development Status](#12-current-development-status).

### What VaultDFIR Is Not

VaultDFIR is an evidence integrity, reproducibility, investigation, and verification workbench designed to integrate with existing forensic ecosystems. It is **not**:

- A SIEM or EDR
- A disk-imaging suite
- A replacement for **Velociraptor**, **Autopsy**, **Plaso**, **Timesketch**, or **DFIR-IRIS**

---

## 02. The Problem

Digital investigations frequently suffer from structural gaps between evidence preservation, analysis, and reporting:

| Problem | Existing limitation | VaultDFIR approach |
|---|---|---|
| **Integrity disconnected from analysis** | Hash verification is often separated from the investigation workflow | Analysis and derived timelines are cryptographically bound to hashed, write-once originals |
| **Weak portable proof** | Simple pass/fail hash checks do not localize tampering or prove custody history | Signed manifests, RFC 9162 Merkle trees, and hash-chained custody events |
| **Manual correlation** | Investigators manually connect events across disparate log sources | Deterministic correlation engine (`ProcessGuid`, logon sessions, user SIDs) outside the LLM |
| **Unreliable AI findings** | Cloud LLMs risk data exposure and produce unsupported or fabricated claims | Local-only LLM behind strict schema, citation, field-claim, and abstention validators |
| **Excessive evidence disclosure** | Sharing full evidence packages exposes unrelated or sensitive case data | Selective disclosure packages with set-level Merkle inclusion proofs |
| **Poor reproducibility** | Parser drift and ad-hoc analysis make investigations hard to replay | Versioned parsers, deterministic event IDs (`VDF-Event v1`), and recorded AI run inputs |
| **Documentation burden** | Manual preparation of electronic-evidence annexes is time-consuming | Technical annex drafting assistance for **BSA §63** (India) |

---

## 03. What Makes VaultDFIR Different

1. **Portable, Independently Verifiable Integrity & Custody**
   Signed DSSE-style PAE envelopes (`vdf-manifest/1`, `vdf-custody/1`, `vdf-checkpoint/1`) are the source of truth—not database columns. An independent pure-Python reference verifier (`tools/refverify`, built from `spec/`) can verify exports without trusting the VaultDFIR application or database.

2. **Machine-Validated, Source-Grounded AI Findings**
   The local LLM never receives raw evidence files, never modifies originals, and has no network or tool access. Every proposed finding must pass programmatic validation: JSON schema conformance, citation alias existence, field-level claim matching, timestamp matching, and causal-language rules—or else abstain.

3. **Selective Evidence Disclosure with Inclusion Proofs**
   Investigators can export a subset of artifacts with signed manifests, custody slices, checkpoints, and set-level Merkle inclusion proofs (`vdf-set/1`), proving an artifact belonged to a committed set without disclosing other artifacts' contents or names.

4. **Indian Electronic-Evidence Documentation Assistance (BSA §63)**
   Designed with an initial focus on India, VaultDFIR includes planned technical annex drafting assistance for Bharatiya Sakshya Adhiniyam (BSA) §63—explicitly framed as **documentation assistance**, never as legal certification or guaranteed court admissibility.

> [!IMPORTANT]
> **AI does not become the source of truth. Evidence does.**
> AI output is treated as untrusted analytical metadata. Findings must cite existing deterministic event IDs (`event_uid`) backed by `raw_record_sha256` provenance, and an analyst must review and approve every finding.

---

## 04. Architecture Overview

VaultDFIR uses a modular monolith + background worker + isolated Rust signer architecture—avoiding microservice sprawl while enforcing strict cryptographic and process boundaries.

```mermaid
flowchart LR
  subgraph AppLayer["Application Layer"]
    UI["React 19 SPA"]
    API["FastAPI Backend\n(auth, cases, evidence, custody,\nforensics, timeline, ai, export, reports)"]
  end

  subgraph ProcLayer["Processing Layer"]
    WRK["Background Worker\n(Postgres-backed job runner)"]
    SBX[["Parser Sandbox\n(subprocess: pyevtx-rs)"]]
  end

  subgraph TrustLayer["Cryptographic Trust Layer"]
    SIG["Rust Signer (vdf-signer)\nUnix socket + own head log"]
    CORE[["Rust Core & CLI\n(vdf-core / vdf-cli)"]]
  end

  subgraph StorageLayer["Storage Layer"]
    PG[("PostgreSQL 16+\n(Metadata & Index)")]
    VAULT[("Content-Addressed Vault\n(Immutable, 0444)")]
  end

  subgraph AILayer["AI Layer (Internal Network)"]
    OLL["Ollama\n(Local LLM Runtime)"]
  end

  subgraph ExtBoundary["External Verification Boundary"]
    TSA[("Optional RFC 3161 TSA\n(Allow-listed)")]
    VER["Offline Verification\n(vdf-cli / tools/refverify)"]
  end

  UI -->|HTTPS + CSRF| API
  API --> PG
  API -->|Enqueue Jobs| PG
  WRK --> PG
  WRK --> VAULT
  WRK --> SBX
  API -->|Sign Request| SIG
  WRK -->|Sign Request| SIG
  API --> CORE
  WRK --> CORE
  WRK -->|Internal HTTP| OLL
  SIG -.->|Checkpoint Hash Only| TSA
  VAULT -.->|Exported Package| VER
```

---

## 05. Trust Boundaries

The integrity model never relies on the network-facing API or worker alone; forging history requires compromising both the high-trust signer key (`TB2`) and defeating external witness anchors (`TB4`).

```mermaid
flowchart TB
  subgraph TB0["TB0 — Untrusted"]
    U["Browser / Uploaded Files / Evidence Content / Model Output"]
  end

  subgraph TB1["TB1 — Semi-Trusted (No Signing Key)"]
    API["FastAPI API & Background Worker\n(Authenticated, policy-controlled)"]
  end

  subgraph TB2["TB2 — High-Trust"]
    SIG["Rust Signer + Key Volume + Vault Store Ownership\n(Enforces seq & prev_hash; anti-rewind)"]
  end

  subgraph TB3["TB3 — Sandboxed"]
    SBX["Parser Subprocess & Ollama\n(Read-only data in, text/JSON out, no network)"]
  end

  subgraph TB4["TB4 — External Witnesses & Independent Verification"]
    EXT["RFC 3161 TSA / Auditor Checkpoints / Offline Verifier"]
  end

  TB0 -->|Untrusted Input| TB1
  TB1 -->|Typed Sign Requests| TB2
  TB1 -->|Isolated Execution| TB3
  TB2 -.->|Checkpoint Anchors| TB4
```

- **Browser is untrusted:** Evidence is never rendered as raw HTML; all inputs are untrusted.
- **API & Worker hold no signing keys:** They cannot sign arbitrary bytes or rewrite custody history.
- **Signer is high-trust:** Enforces monotonic `seq` and `prev_hash` against its own head log.
- **PostgreSQL is an index, not the integrity authority:** Verification trusts signed envelopes, not relational columns.
- **Original evidence is immutable:** Stored write-once with `0444` read-only permissions.
- **AI is read-only:** Isolated on an `internal: true` Docker network with no outbound internet access.
- **Independent verification:** Recipients verify exports offline without trusting the VaultDFIR UI or database.

---

## 06. Evidence Ingestion Pipeline

Every uploaded artifact passes through quarantine, independent worker re-hashing, fixed-size chunking, Merkle tree construction, atomic storage, and signed custody recording before any parsing begins.

```mermaid
sequenceDiagram
  participant U as Investigator
  participant A as FastAPI API
  participant Q as Quarantine (tmp)
  participant W as Worker (vdf-core)
  participant V as Vault Store (0444)
  participant S as Rust Signer
  participant D as PostgreSQL

  U->>A: 1. Upload evidence stream
  A->>Q: 2-3. Stream to quarantine + compute SHA-256
  A->>D: Record artifact (status=quarantined) & enqueue job
  W->>Q: 4. Independently re-hash stream
  W->>Q: 5-6. Chunk (1 MiB) & build RFC 9162 Merkle tree
  W->>V: 7-8. Atomic move to content-addressed store + chmod 0444
  W->>S: 9-10. Sign vdf-manifest/1 + ARTIFACT_INGESTED custody event
  S-->>W: Return signed envelopes (seq & prev_hash verified)
  W->>D: Store envelopes, mark status=verified
  W->>W: 11. Post-storage verification read-back
```

---

## 07. Forensic Pipeline & Local AI

Parsing runs only on `verified` artifacts inside a sandboxed subprocess. Deterministic correlation happens in code **before** the local LLM ever sees the data.

```mermaid
flowchart LR
  V["Verified Artifact\n(EVTX / Sysmon)"] --> SBX["Sandboxed Parser\n(pyevtx-rs, no net, rlimits)"]
  SBX --> NORM["VDF-Event v1\n(Deterministic IDs + raw_record_sha256)"]
  NORM --> CORR["Deterministic Correlation\n(ProcessGuid, LogonId, User SID)"]
  CORR --> RET["Deterministic Retrieval\n(SQL Filters + Postgres FTS)"]
  RET --> LLM["Local LLM (Ollama)\n(JSON Schema, temp 0)"]
  LLM --> VAL{"Strict Validator\n(Schema, Citations, Fields,\nCausal Language)"}
  VAL -->|Pass| PROP["Proposed Finding"]
  VAL -->|Fail| ABST["Repair / Abstain"]
  PROP --> REV["Analyst Review\n(Verify / Edit / Reject)"]
  REV --> APPR["Approved Finding\n(Custody Event Recorded)"]
```

**Strict AI Guardrails:**
- **Never** receives raw evidence files.
- **Never** modifies original evidence or creates evidence records.
- **Cannot** invent valid citations (all `E1..En` aliases are checked against retrieved `event_uid`s).
- **Cannot** bypass validation or independently establish forensic conclusions.
- **Abstains** explicitly when evidence is insufficient.

---

## 08. Cryptographic Integrity

| Component | Technology / Standard |
|---|---|
| **Hashing** | SHA-256 (FIPS 180-4) over full byte stream |
| **Merkle Trees** | RFC 9162 (`vdf-merkle-sha256-v1`, `0x00` leaf / `0x01` node domain separation) |
| **Chunk Size** | Fixed 1 MiB (1,048,576 B) |
| **Digital Signatures** | Pure Ed25519 (RFC 8032) |
| **Signature Envelope** | DSSE-style PAE (`"DSSEv1"`) over RFC 8785 JCS canonical JSON |
| **Key Protection** | Argon2id (≥ 64 MiB, t ≥ 3) |
| **Authenticated Encryption** | XChaCha20-Poly1305 |
| **Trusted Timestamps** | Optional RFC 3161 TSA (checkpoint hash only) |

- **Content Addressing & Chunk Localization:** Artifacts are stored by SHA-256 with a `leaves.bin` sidecar, enabling chunk-level tamper localization without rebuilding the tree from scratch.
- **Custody-Chain Linkage & Checkpoints:** Every custody event (`vdf-custody/1`) chains `prev_hash` and `seq`. Periodic `vdf-checkpoint/1` envelopes anchor the chain head and can be witnessed externally.
- **Integrity ≠ Authenticity or Admissibility:** Cryptographic verification proves bytes have not changed since ingest; it does **not** prove collection authenticity outside the vault or guarantee legal admissibility.

---

## 09. Selective Disclosure

Investigators can export specific artifacts for external review without exposing the entire case.

```mermaid
flowchart LR
  INV["Investigation\n(N Artifacts)"] --> SEL["Selected Evidence\nSubset"]
  SEL --> PKG["Package Construction\n(Artifacts, Manifests, Custody Slices,\nCheckpoints, Public Keys)"]
  PKG --> PROOF["Set-Level Merkle\nInclusion Proofs (vdf-set/1)"]
  PROOF --> EXP["Signed Export\n(vdf-package/1)"]
  EXP --> REC["Independent Recipient\nOffline Verification"]
```

**Honest Leakage Semantics:** Set-level Merkle inclusion proofs prove that a disclosed artifact belonged to a committed set of `N` artifacts at a given checkpoint. They **do** reveal `N` (the total tree size) and opaque sibling hashes, while keeping other artifacts' contents and filenames undisclosed.

---

## 10. Tech Stack

| Layer | Planned Stack | Current Status |
|---|---|---|
| **Core / Signer / CLI** | Rust (`vdf-core`, `vdf-cli`, `vdf-signer`) | Skeleton in [`core/`](core/) (Phase 1) |
| **Reference Verifier** | Python 3.12 (`tools/refverify`) | Skeleton in [`tools/refverify/`](tools/refverify/) (Phase 1) |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic | Skeleton in [`backend/`](backend/) (Phase 2–3) |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS, TanStack Query & Table | **Bootstrapped & verified** in [`frontend/`](frontend/) |
| **Database** | PostgreSQL 16+ | Planned (Phase 2) |
| **Storage** | Content-addressed filesystem vault (write-once, `0444`) | Planned (Phase 2) |
| **AI** | Ollama (optional `llama.cpp`), local GGUF with SHA-256 verification | Planned (Phase 5) |
| **Deployment** | Docker Compose (non-root, read-only root FS, dropped caps, internal AI net) | Skeleton in [`deploy/`](deploy/) |

---

## 11. Security Model

- **Immutable Originals:** Write-once storage with `0444` permissions; re-verified before every parse run.
- **Normative Core + Independent Verifier:** One Rust cryptographic implementation (`core/`) paired with an independent Python reference verifier (`tools/refverify/`) built strictly from `spec/`.
- **Signer Policy & Anti-Rewind:** `vdf-signer` validates `seq == head_seq + 1` and `prev_hash == head_hash` against its own head log, preventing silent history rewrites or DB rollbacks.
- **Sandboxed Parsing:** `pyevtx-rs` runs in a subprocess with no network, read-only artifact mount, `rlimits`, and wall-clock timeouts.
- **Network Isolation:** Zero telemetry; core services have no outbound network access (except an optional, admin-allowlisted RFC 3161 TSA).

---

## 12. Current Development Status

![Phase 0 Complete](https://img.shields.io/badge/Phase%200-Complete-10b981?style=flat-square)
![Phase 1 Not Started](https://img.shields.io/badge/Phase%201-Not%20Started-f59e0b?style=flat-square)

**Phase 0 is complete:** the repository skeleton, `CLAUDE.md`, `PROJECT_STATE.md`, `DEVELOPMENT_GUIDE.md`, `API_CONTRACTS.md`, 13 architecture documents (`docs/00`–`docs/12`), 20 ADRs, and the frontend Vite/React/TypeScript bootstrap (`lint`, `typecheck`, `test`, `build`) are in place. **Phase 1 has not started.**

| Phase | Milestone | Status |
|---|---|---|
| **Phase 0** | Foundation, Architecture & 20 ADRs | **Complete** |
| **Phase 1** | Core Rust Integrity Engine (`vdf-core`, `vdf-cli`, `tools/refverify`) | Not Started |
| **Phase 2** | Evidence Vault, Case Management & Signer | Planned |
| **Phase 3** | Backend & Forensic Processing (EVTX / Sysmon) | Planned |
| **Phase 4** | Timeline & Deterministic Correlation | Planned |
| **Phase 5** | Local AI Investigation & Validation | Planned |
| **Phase 6** | Selective Disclosure, Offline Verification & Hardening | Planned |

---

## 13. Getting Started — Development Preview

Full installation and Docker Compose execution are **coming soon** (starting in Phase 1/2). Currently, developers can inspect the architecture documentation in [`docs/`](docs/) and run the verified frontend checks:

```bash
cd frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

For planned toolchain requirements (Rust, Python 3.12 + `uv`, Node.js, Docker), see [`DEVELOPMENT_GUIDE.md`](DEVELOPMENT_GUIDE.md).

### Contributing to Phase 1 (Core Rust Integrity Engine)

Phase 1 focuses on building `vdf-core`, `vdf-cli`, and the independent Python reference verifier (`tools/refverify/`). To get started:

1. Read [`docs/04-CRYPTOGRAPHIC-ARCHITECTURE.md`](docs/04-CRYPTOGRAPHIC-ARCHITECTURE.md) and [`docs/11-IMPLEMENTATION-ROADMAP.md`](docs/11-IMPLEMENTATION-ROADMAP.md) to understand the Phase 1 scope and acceptance gates.
2. Inspect the normative specifications in [`spec/`](spec/) and the workspace skeletons in [`core/`](core/) and [`tools/refverify/`](tools/refverify/).
3. Review [`CLAUDE.md`](CLAUDE.md) and [`.github/CODEOWNERS`](.github/CODEOWNERS) for engineering conventions and dual-review requirements on security-critical paths.

---

## 14. Who Should Use VaultDFIR?

- **Independent DFIR Consultants:** Deliver verifiable evidence packages to clients without requiring proprietary viewers.
- **Small Incident Response Teams (≤ 10):** Maintain structured case custody and deterministic timelines on self-hosted hardware.
- **Digital Forensic Researchers & Academia:** Study reproducible parsing, Merkle-based custody, and grounded local AI validation.
- **Cybersecurity Engineers:** Integrate cryptographic integrity and offline verification into incident workflows.

---

## 15. Contributing

Contributions are welcome as the project moves into **Phase 1 (Core Rust Integrity Engine)**.

- **Architecture & Discussions:** Review [`docs/`](docs/) and [`docs/12-ARCHITECTURE-DECISIONS.md`](docs/12-ARCHITECTURE-DECISIONS.md) before proposing changes.
- **Security-Critical Paths:** Changes to `core/`, `spec/`, `backend/app/custody/`, `backend/app/auth/`, AI validators, and `deploy/` require dual review per [`.github/CODEOWNERS`](.github/CODEOWNERS).
- **Security Issues:** See [`SECURITY.md`](SECURITY.md) for responsible disclosure.

---

## 16. License

Licensed under the **MIT License** — Copyright (c) 2026 Saugat Rauniyar. See [`LICENSE`](LICENSE) for details.

---

<div align="center">

### **Every finding traceable. Every investigation reproducible. Every proof independently verifiable.**

If you believe digital forensics deserves verifiable integrity and grounded local AI, **star the [VaultDFIR repository](https://github.com/raw-swag/VaultDFIR)**, **watch development**, and **join us for Phase 1** by reviewing the [Implementation Roadmap](docs/11-IMPLEMENTATION-ROADMAP.md) and [Development Guide](DEVELOPMENT_GUIDE.md).

</div>
