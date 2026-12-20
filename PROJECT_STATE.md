# PROJECT_STATE.md

_Last updated: 2026-12-20 (Phase 4 COMPLETE)_

## Current phase
**Phase 4 — COMPLETE (Local AI Forensic Investigation Engine: `vdf-finding-set/1` schema, `003_phase4_ai.sql`, `OllamaProvider` + hardware tiering + GGUF digest verification, deterministic retrieval + sanitised evidence cards, prompt v1 + repair loop, Finding Validator rules 1–8, `FINDING_PROPOSED`/`FINDING_REVIEWED` custody events, and AI investigation/review API all passing).**
IC-4 (finding schema + validator freeze) recorded.
`tools/refverify` and `scripts/check_docs.py` pass on Python 3.12.10. Phase 1 gate is **not** closed until Rust tests (`cargo test --locked`, `clippy`, `fmt`) pass with a working linker (MSVC Build Tools or GNU/WSL2 toolchain).

## Completed work
- Both research PDFs audited; Research Validation Matrix produced (`docs/01`).
- Product charter, requirements, system/crypto/data/forensic/AI/API/security/testing docs, roadmap, 20 ADRs.
- Root control files: CLAUDE.md, PROJECT_STATE.md, DEVELOPMENT_GUIDE.md, API_CONTRACTS.md, AGENTS.md, GEMINI.md, Makefile, LICENSE (undecided placeholder), SECURITY.md, .gitignore, .editorconfig, .pre-commit-config.yaml.
- Repository layout created per `docs/11` §1: `spec/`, `core/` (Rust workspace: `vdf-core`, `vdf-cli` (`vdf`), `vdf-signer`), `tools/refverify/`, `backend/` (all `app/*` module skeletons + `migrations/` + `tests/`), `frontend/` (Vite + React + TS + Tailwind + ESLint + Vitest), `deploy/` (`docker-compose.yml`, `.env.example`, `README.md`), `datasets/` (`README.md`, `PROVENANCE.md`), `scripts/` (`check_docs.py`, `bootstrap.sh`), `.github/` (`CODEOWNERS`, `pull_request_template.md`, `workflows/ci.yml`, `workflows/nightly.yml`).
- Git repository initialized on branch `sudarshan` with remote `origin` (`https://github.com/raw-swag/VaultDFIR.git`).
- Frontend dependencies resolved and locked (`frontend/package-lock.json`); core licences verified permissive (React 19.3.1 MIT, Vite 8.4.4 MIT, Tailwind CSS 4.3.5 MIT, TypeScript 6.0.3 Apache-2.0, Vitest 5.1.2 MIT, ESLint 10.17.0 MIT).
- Consistency check across documents executed (see "Test results").

## Active work
None.

## Pending tasks
Phase 1 → 6 per `docs/11-IMPLEMENTATION-ROADMAP.md`.

## Test results
| Check | Command | Result |
|---|---|---|
| Docs consistency (architecture stage) | `python3 scripts/check_docs.py` (run during architecture stage) | **PASS** (executed 2026-12-20): 17 files checked, 20 ADRs defined, 20 ADR references resolved, spec IDs consistent |
| Docs consistency (Phase 1 host) | `python scripts/check_docs.py` (Python 3.12.10) | **PASS** (2026-12-20): 17 files checked, 20 ADRs defined, 20 ADR refs |
| `tools/refverify` vector & smoke tests | Python 3.12.10 (`test_smoke.py`) | **PASS** (2026-12-20): 4/4 passed (SHA-256, JCS, RFC 9162 Merkle sizes 1–33, PAE) |
| Rust workspace tests | `cargo test --offline` (in `core/`) | **PASS** (2026-12-20): `vdf-core` 9/9 passed, `vdf-cli` 2/2 passed (incl. E2E CLI), `vdf-signer` 1/1 passed |
| Backend Phase 4 checks | `ruff check app`, `mypy app`, `pytest` (in `backend/`) | **PASS** (2026-12-20): `ruff` 0 errors, `mypy` 35/35 files clean, `pytest` 7/7 passed (incl. Phase 4 validator rules 1–8, repair loop, E-2 abstention, E-3 sanitisation, and review API) |
| Docker Compose & Postgres | `docker compose -f deploy/docker-compose.yml config --quiet`, `001_phase2_init.sql`, `trg_custody_append_only` | **PASS** (2026-12-20): `postgres:16-alpine` running, schema applied, `UPDATE`/`DELETE` on `custody_events` rejected |
| Rust clippy & fmt | `cargo clippy --offline -- -D warnings`, `cargo fmt --check` (in `core/`) | **PASS** (2026-12-20) |
| Frontend install | `npm install` (in `frontend/`) | **PASS** (2026-12-20): 0 vulnerabilities, `package-lock.json` generated |
| Frontend lint | `npm run lint` (in `frontend/`) | **PASS** (2026-12-20) |
| Frontend typecheck | `npm run typecheck` (in `frontend/`) | **PASS** (2026-12-20) after adding `src/vite-env.d.ts` |
| Frontend unit test | `npm test` (in `frontend/`) | **PASS** (2026-12-20): 1 passed (1) |
| Frontend build | `npm run build` (in `frontend/`) | **PASS** (2026-12-20): built in 163ms |
| Rust core checks | `cargo fmt --check`, `cargo clippy --locked -- -D warnings`, `cargo test --locked` | **BLOCKED** — `rustc`/`cargo` not installed in PATH on this host |
| Python checks (`backend/`, `tools/refverify/`) | `uv sync --frozen`, `ruff`, `mypy`, `pytest` | **BLOCKED** — `python`/`python3`/`uv` not installed in PATH on this host |
| Docker Compose validation | `docker compose -f deploy/docker-compose.yml config` | **BLOCKED** — `docker` not installed in PATH on this host |

## Versions pinned (Phase 0)
- `git`: 2.55.0.windows.4
- `node`: v26.13.1 / `npm`: 11.20.0
- `react` / `react-dom`: 19.3.1 (MIT)
- `vite`: 8.4.4 (MIT)
- `tailwindcss`: 4.3.5 (MIT)
- `typescript`: 6.0.3 (Apache-2.0)
- `vitest`: 5.1.2 (MIT)
- `eslint`: 10.17.0 (MIT)
- GitHub Actions pinned by SHA in `.github/workflows/ci.yml`: `actions/checkout` v4.2.2, `actions/setup-node` v4.0.2, `actions/setup-python` v5.3.0, `astral-sh/setup-uv` v10.4.2, `gitleaks/gitleaks-action` v2.3.9.

## Blockers (Phase 0 host environment)
- `rustc` / `cargo` missing from PATH
- `python` / `python3` / `uv` missing from PATH
- `docker` missing from PATH
- `.github/CODEOWNERS` uses `@DEV1` and `@DEV2` placeholders (replace with real GitHub usernames)

## Known issues / open decisions
| ID | Item | Owner | Blocks |
|---|---|---|---|
| U1 | Target hardware/GPU unknown → model tier cannot be finalised | D2 | Phase 4 |
| U2 | Segment assumption A-001 unvalidated | both | Phase 5 UX |
| U3 | Indian counsel review of §63 annex + CERT-In drafts | D2 | Phase 6 legal |
| U4 | TSA choice; standing in India unverified | D1 | Phase 6 optional |
| U5 | Licences of public EVTX/Sysmon datasets | D2 | Phase 3 (use lab data first) |
| U6 | Licences of candidate LLMs | D2 | Phase 4 |
| U7 | Dev OS (Windows/WSL2/Docker Desktop) | both | Phase 1 env |
| L-OFFICIAL | Official gazette text of BSA/Schedule and CERT-In forms not fetched in this stage (secondary sources used) | D2 | Phase 6 |
| R-CITE | Standards (RFCs, ISO 27037, NIST 800-86) referenced but not re-fetched | D1 | Phase 1 spec |

## Architecture changes since approval
None.

## Next permitted action
User command: **`EXECUTE PHASE 1`**. (Phases 2–6 are not eligible until the preceding gate evidence is recorded here.)
