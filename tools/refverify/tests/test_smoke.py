"""Phase 0 smoke test for tools/refverify."""

import refverify


def test_package_imports() -> None:
    assert refverify.__doc__ is not None
