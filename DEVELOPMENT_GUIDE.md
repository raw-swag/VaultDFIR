# DEVELOPMENT_GUIDE.md

> **Status: PARTIALLY VERIFIED (Phase 0, 2026-12-20).** Frontend lint/typecheck/test/build are verified on this host. Rust, Python 3.12/`uv`, and Docker commands remain **PLANNED** until those toolchains are installed. Do not treat unrun commands as working.

## 1. Environment requirements (target)
| Item | Version (pin in Phase 1) | Needed from |
|---|---|---|
| Git | ≥ 2.40 | P1 |
| Rust toolchain (rustup, stable) | pinned via `rust-toolchain.toml` | P1 |
| Python | 3.12 + `uv` (or pip + venv) | P1 (refverify), P2 |
| Node.js | LTS (20/22) + npm | P5 |
| Docker Engine/Desktop + Compose v2 | ≥ 24 | P2 |
| PostgreSQL | 16+ (via Compose) | P2 |
| Ollama (optional profile `ai`) | pinned | P4 |
| Hardware | ≥ 16 GB RAM recommended; GPU optional (see doc 07 tiers) | P4 |
| OS | Linux/macOS native; Windows via WSL2 + Docker Desktop | all |

## 2. Local installation (planned flow)
```bash
git clone <repo> vaultdfir && cd vaultdfir
make bootstrap            # installs toolchains check, pre-commit hooks, builds core
cp deploy/.env.example deploy/.env      # edit secrets locally; never commit
```

## 3. Dependency setup (planned)
- Rust: `cargo fetch --locked` (lockfile committed); `cargo install cargo-audit cargo-deny cargo-fuzz`.
- Python: `uv sync --frozen` in `backend/` and `tools/refverify/`.
- Frontend: `npm ci` in `frontend/` — `npm install` + `lint`/`typecheck`/`test`/`build` **VERIFIED (2026-12-20)** with Node v26.13.1 / npm 11.20.0.

## 4. Running (planned)
- **Phase 1 (core only):** `cargo build -p vdf-cli` → `./target/debug/vdf keys init --dev` → `vdf ingest sample.bin` → `vdf verify artifact …`.
- **Phase 2+:** `docker compose -f deploy/docker-compose.yml up --build`; API docs at `/api/v1/docs` (dev only).
- **AI profile (Phase 4):** `docker compose --profile ai up`; import a model with `vdf-ai import-model <gguf>` (offline, SHA-256 verified).

## 5. Running tests (planned)
```bash
make test-core      # cargo fmt --check, clippy -D warnings, cargo test, audit, deny
make test-ref       # pytest tools/refverify + differential tests
make test-backend   # ruff, mypy, pytest (needs Compose services)
make test-frontend  # eslint, tsc, vitest, build — VERIFIED (2026-12-20) via npm run lint/typecheck/test/build
make test-e2e       # Playwright against Compose stack
make test-ai-eval   # long; not in default CI
```
Record every executed result in `PROJECT_STATE.md`.

## 6. Database (planned, Phase 2)
`alembic upgrade head` (inside `api` container); roles: `vdf_app` (DML, no UPDATE/DELETE on append-only tables), `vdf_migrator`, `vdf_readonly`.

## 7. Docker workflows (planned)
Services and networks in doc 03 §6. Dev mode: `VDF_MODE=dev` (dev keys, banner). Production mode refuses dev keys, requires TLS proxy, secrets files, non-default passwords.

## 8. Backups (Phase 6)
`scripts/backup.sh`, `scripts/restore_drill.sh` (restore + `vdf verify --all`).

## 9. Troubleshooting (grows with phases)
| Symptom | Likely cause |
|---|---|
| Signer refuses to start | Passphrase secret missing or dev key in production mode |
| `EVIDENCE_HASH_MISMATCH` on upload | Client declared wrong SHA-256 or truncated upload |
| Verification FAIL after restore | Backup older than last checkpoint → treat as rollback (doc 09 §11) |
| LLM too slow / OOM | Hardware tier too low; run `vdf-ai doctor`, choose smaller model/template |
| Windows path errors | Use WSL2 paths inside containers; avoid NTFS bind mounts for `vault/` (permissions semantics) |

## 10. Workflow rules
Branch per task, PR with non-author review (both for security-critical paths), conventional commits, no force-push, CI green before merge. Claude/agents must not commit/push without explicit authorization.
