# VaultDFIR Deployment (`deploy/`)

> **Phase 0 status:** `docker-compose.yml` defines the target service topology,
> networks, volumes, and hardening defaults. All application services currently
> run placeholder entrypoints until their respective phases are implemented.

## Networks (per `docs/03` §6)
- `frontend`: reverse proxy / `web` ↔ `api`.
- `backend`: `internal: true` — `api`, `worker`, `postgres`, `signer`.
- `ai`: `internal: true` — `worker` ↔ `ollama` (optional profile `ai`).

## Volumes
- `pgdata`: PostgreSQL data directory.
- `vault`: immutable evidence objects (mounted read-only by `api`, write-once
  managed by `worker` in Phase 2).
- `keys`: signing keys (mounted exclusively by `signer`).
- `models`: local LLM weights for `ollama`.

## Dev mode vs Production mode
- **Dev mode (`VDF_MODE=dev`):** permits `--dev-keys` and displays a prominent
  dev-mode warning banner. Intended strictly for local development with
  synthetic data.
- **Production mode (`VDF_MODE=prod`):** refuses dev keys, requires a TLS
  reverse proxy (Caddy/nginx), requires Docker secrets/files rather than inline
  passwords, and requires non-default credentials.
