"""Phase 0 smoke test for backend."""

import app


def test_app_imports() -> None:
    assert app.__doc__ is not None
