# 03 — System Architecture

## 1. Principles
1. Originals are write-once; everything derived is separate and reproducible.
2. One normative integrity implementation (Rust core), one independent reference verifier (Python) built from the spec.
3. Modular monolith + one worker + one signer; no microservice sprawl.
4. AI is a read-only analytical layer behind validators.
5. Trust no input: filenames, EVTX content, and model output are all untrusted.

## 2. Component overview
```mermaid
flowchart LR
  subgraph Browser
    UI[React SPA]
  end
  subgraph Host["Docker Compose host (single organization)"]
    API[FastAPI api\nmodules: auth, cases, evidence,\ncustody, forensics, timeline, ai, export, reports]
    WRK[worker\nPostgres-backed job runner]
    SBX[[parser sandbox\nsubprocess: pyevtx-rs]]
    SIG[signer\nRust, unix socket,\nown volume + head log]
    CORE[[vdf CLI / vdf-core\nhash, merkle, verify]]
    PG[(PostgreSQL)]
    VAULT[(vault store\ncontent-addressed, 0444)]
    OLL[Ollama\ninternal network only]
  end
  UI -->|HTTPS, cookie+CSRF| API
  API --> PG
  API -->|enqueue| PG
  WRK --> PG
  WRK --> VAULT
  WRK --> SBX
  API -->|sign request| SIG
  WRK -->|sign request| SIG
  API --> CORE
  WRK --> CORE
  WRK -->|HTTP, internal| OLL
  TSA[(RFC 3161 TSA\noptional, allowlisted)]
  SIG -.checkpoint hash only.-> TSA
```

## 3. Service responsibilities
| Service | Responsibility | Must not |
|---|---|---|
| `web` | Presentation, evidence inspection UI, verification UI | Hold secrets; render evidence as HTML |
| `api` | AuthN/Z, case/evidence/finding CRUD, upload streaming, job enqueue, export orchestration | Parse artifacts; hold signing key |
| `worker` | Ingest finalisation (re-hash, Merkle), parse runs, AI runs, verification sweeps, package build | Accept network input |
| `parser sandbox` | Parse one artifact; emit JSONL raw records + diagnostics | Network, write outside tmp, read other cases |
| `signer` | Sign canonical payloads under policy; keep an independent per-case head log (seq, head hash) | Sign arbitrary bytes; accept requests that skip/rewind a sequence |
| `vdf` CLI/core | Normative hash/Merkle/manifest/chain verification; used by API, worker, auditors, recipients | Depend on the database |
| `postgres` | Metadata, events, findings, jobs, sessions; custody envelopes (index copy) | Be the sole source of integrity truth |
| `vault store` | Immutable artifacts, leaf lists, signed envelopes | Allow overwrite/delete outside the retention workflow |
| `ollama` | Local inference | Reach the internet at runtime |

## 4. Trust boundaries
```mermaid
flowchart TB
  subgraph TB0["TB0 Untrusted: browsers, uploaded files, evidence content, model output"]
  end
  subgraph TB1["TB1 Semi-trusted: api, worker (network-facing logic, no key)"]
  end
  subgraph TB2["TB2 High-trust: signer + key volume + vault store ownership"]
  end
  subgraph TB3["TB3 Sandboxed: parser subprocess, Ollama (data in, text out)"]
  end
  subgraph TB4["TB4 External witnesses: TSA, auditor-held checkpoints, offline ORK"]
  end
  TB0-->TB1-->TB2
  TB1-->TB3
  TB2-.->TB4
```
The integrity story never relies on TB1 alone: forging history requires TB2 (key) **and** defeating TB4 anchors.

## 5. Data flows
### 5.1 Ingestion
```mermaid
sequenceDiagram
  participant U as Analyst
  participant A as api
  participant Q as quarantine tmp
  participant W as worker
  participant S as signer
  participant V as vault store
  participant D as PostgreSQL
  U->>A: POST /cases/{id}/artifacts (stream)
  A->>Q: write while hashing SHA-256 (size cap)
  A->>D: artifact(status=quarantined), job
  W->>Q: re-hash + chunk + Merkle (vdf-core)
  W->>V: atomic move to objects/sha256/.., chmod 0444, write leaves.bin
  W->>S: sign manifest + ARTIFACT_INGESTED custody event
  S-->>W: signed envelopes (seq checked vs head log)
  W->>D: store envelopes, status=verified
  W->>W: post-store verification read-back
```
### 5.2 Parse → timeline → AI
`artifact → (sandbox) raw records JSONL → normalize → events table (+ raw_record_sha256) → correlation links → retrieval → local LLM → validator → finding(proposed) → analyst review → custody event`.

## 6. Deployment architecture
- `docker-compose.yml` services: `web`, `api`, `worker`, `signer`, `postgres`, `ollama` (profile `ai`), optional `proxy` (Caddy/nginx, TLS).
- Networks: `frontend` (proxy↔api), `backend` (api/worker/postgres/signer), `ai` (`internal: true`; worker↔ollama only).
- Volumes: `pgdata`, `vault` (owned by uid 10001, api/worker mount RW only on `quarantine/` and via a narrow finalise path; `objects/` written by worker only), `keys` (signer only), `models` (ollama).
- Config via env files (`.env.example` committed, secrets via Docker secrets/files); non-root, read-only root FS, dropped capabilities, healthchecks.
- Dev mode adds `--dev-keys` and a dev warning banner; production mode refuses dev keys.

## 7. Integration approach
Adapters are optional modules behind interfaces (`ArtifactParser`, `ExportAdapter`, `ImportAdapter`, `LLMProvider`, `TimestampAuthority`). MVP ships only the parsers and LLM provider needed; IRIS/Plaso/Velociraptor adapters are specified in doc 08 §9 and deferred.

## 8. Why this stays maintainable for two developers
One language per layer (Rust core, Python backend, TS frontend), one DB, no message broker, no vector DB, no K8s, a spec + vectors that make the core testable in isolation, and CODEOWNERS-enforced review on security-critical paths.

## 9. Quality-gate answers (architecture level)
| Question | Answer |
|---|---|
| Smallest valuable MVP | Ingest→verify→parse EVTX/Sysmon→grounded finding→verifiable package |
| Where are trust boundaries | §4 |
| What is stored where | §3 and doc 05 |
| How can the system run locally | Compose, single host; dev guide |

## 10. Technology decisions
Versions are **targets to pin in the phase that first uses them**; licence/support status was checked this session only where noted (✔ = verified 2026-12-20, ○ = to verify at the phase gate).

| Technology | Why | Alternatives rejected (why) | Operational cost | Security implications | Maintenance risk |
|---|---|---|---|---|---|
| **Rust** (core, signer) ○ | Memory-safe, static binaries, strong crypto ecosystem | Python-only (no static verifier; slower), Go (fine, but weaker crypto ecosystem for our needs), C/C++ (memory safety) | Toolchain in CI, learning curve | Small trusted base; `cargo audit/deny` | Low; stable ecosystem |
| **SHA-256** | Interop, HW accel | BLAKE3 (deferred), SHA-3 (rare in practice) | None | Standard | None |
| **Ed25519** (`ed25519-dalek`) ○ | Small, fast, deterministic, RFC 8032 | ECDSA P-256 (nonce pitfalls), RSA (large) | None | Strict verify; key protection per doc 04 | Low |
| **RFC 9162 Merkle** | Standard, vectors | custom tree | None | Domain separation | Low |
| **Python 3.12 + FastAPI + Pydantic v2** ○ | Productive, OpenAPI generated, async I/O for uploads | Go (D2 less productive), Django (heavier, less async), Node (type-sharing not needed) | Moderate | Strict validation, mature ecosystem | Low–medium (dependency churn) |
| **SQLAlchemy 2 + Alembic** ○ | Typed ORM, migrations | raw SQL only (more injection risk), Prisma (not Python) | Low | Parameterised queries | Low |
| **PostgreSQL 16+** ○ | ACID, FTS, JSONB, triggers/RLS | SQLite (concurrency, multi-user), MongoDB (weak constraints) | Backups, tuning | Roles, RLS, append-only triggers | Low |
| **Filesystem CAS store** | Simple, inspectable, fast | MinIO/S3 (licensing/ops), PG large objects | Disk mgmt | POSIX perms, volume encryption | Low |
| **React 18/19 + TypeScript + Vite + Tailwind** ○ | Directive; ecosystem; type safety | Vue/Svelte (team skill), Next.js (SSR unneeded) | Build tooling | CSP-friendly SPA | Medium (frontend churn) |
| **TanStack Query/Table/Virtual** ○ | Virtualised large lists, caching | custom grids | Low | n/a | Low |
| **Timeline viz:** custom canvas/virtualised list first; `vis-timeline`/`visx` optional ○ | Control over 100k+ events | D3-only (effort), commercial widgets (licence) | Medium | Render strings as text | Medium |
| **Graph viz:** Cytoscape.js ○ (MIT) | Mature graph rendering | D3 force (effort), Sigma.js | Low | n/a | Low |
| **evtx / pyevtx-rs** ✔ (Apache-2.0/MIT) | Fast, safe-Rust EVTX | python-evtx (slow), libevtx (LGPL C) | Low | Sandboxed anyway | Medium (single maintainer; mitigated by golden tests, pin versions) |
| **Ollama** ○ (MIT) | Simple local serving, JSON-schema output | llama.cpp direct (more ops), vLLM (GPU-heavy) | Model disk/RAM | Internal network only; model digests | Medium (fast-moving) |
| **llama.cpp** ○ (MIT) | Alternate/fallback runtime | — | Build complexity | same | Medium |
| **Quantised open models** ○ | Local/private | Cloud LLMs (default-off), ForensicLLM (task mismatch, availability unverified) | RAM/VRAM | Licences vary — verify (U6) | Medium (model churn; eval harness absorbs) |
| **Docker Compose** | Single-command local deploy | Kubernetes (overkill), bare metal scripts | Low | Non-root, read-only FS, cap-drop, internal networks | Low |
| **Argon2id / XChaCha20-Poly1305** (RustCrypto, `argon2-cffi`) ○ | Modern password/key KDF + AEAD | bcrypt/scrypt (ok but weaker), PBKDF2 | Low | Parameters recorded | Low |
| **age** ○ | Simple recipient encryption for packages | GPG (usability), custom | Low | Well-reviewed format | Low |
| **CI: GitHub Actions** ○ | Common, free for students | GitLab CI | Low | Pin actions by SHA | Low |
| **Quality tooling:** ruff, mypy, pytest, cargo clippy/fmt/audit/deny, eslint, vitest, Playwright, gitleaks, trivy, CycloneDX ○ | Gates in doc 10 §9 | — | Low | Supply-chain visibility | Low |
