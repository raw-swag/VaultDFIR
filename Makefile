.PHONY: bootstrap test-core test-ref test-backend test-frontend test-docs lint

bootstrap:
	bash scripts/bootstrap.sh

test-core:
	cargo fmt --manifest-path core/Cargo.toml -- --check
	cargo clippy --manifest-path core/Cargo.toml --all-targets --locked -- -D warnings
	cargo test --manifest-path core/Cargo.toml --locked
	cargo audit --file core/Cargo.lock
	cargo deny --manifest-path core/Cargo.toml check

test-ref:
	cd tools/refverify && uv sync --frozen && uv run ruff check . && uv run mypy --strict . && uv run pytest -q

test-backend:
	cd backend && uv sync --frozen && uv run ruff check . && uv run mypy --strict app && uv run pytest -q

test-frontend:
	cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build

test-docs:
	python3 scripts/check_docs.py

lint:
	cargo fmt --manifest-path core/Cargo.toml -- --check
	cargo clippy --manifest-path core/Cargo.toml --all-targets --locked -- -D warnings
	cd tools/refverify && uv run ruff check . && uv run mypy --strict .
	cd backend && uv run ruff check . && uv run mypy --strict app
	cd frontend && npm run lint && npm run typecheck
