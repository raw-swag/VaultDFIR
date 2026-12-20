"""Phase 2 API, auth, RBAC, vault, and custody tests."""

import base64
import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import create_app


def _setup_client(tmp_path: Path) -> TestClient:
    app = create_app(vault_root=tmp_path / "vault")
    app.state.auth_store.create_user("u-inv", "alice", "secret-pass", "investigator")
    app.state.auth_store.create_user("u-view", "bob", "viewer-pass", "viewer")
    return TestClient(app)


def test_health_and_auth_rbac_vault_custody(tmp_path: Path) -> None:
    client = _setup_client(tmp_path)

    assert client.get("/health").json() == {"status": "ok"}

    # Unauthenticated rejected
    assert client.get("/cases").status_code == 401

    # Login investigator
    r_login = client.post("/auth/login", json={"username": "alice", "password": "secret-pass"})
    assert r_login.status_code == 200
    tok = r_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    # Viewer cannot create case
    r_v_login = client.post("/auth/login", json={"username": "bob", "password": "viewer-pass"})
    v_headers = {"Authorization": f"Bearer {r_v_login.json()['access_token']}"}
    assert client.post("/cases", json={"case_id": "c1", "title": "T"}, headers=v_headers).status_code == 403

    # Investigator creates case
    r_case = client.post("/cases", json={"case_id": "c1", "title": "Incident 1"}, headers=headers)
    assert r_case.status_code == 201

    # Non-member cannot list or access case
    assert client.get("/cases", headers=v_headers).json() == []
    assert client.get("/cases/c1/custody", headers=v_headers).status_code == 403

    # Ingest evidence with client sha256 check
    payload = b"forensic-artifact-bytes-1234"
    digest = hashlib.sha256(payload).hexdigest()
    b64 = base64.b64encode(payload).decode("ascii")

    # Mismatched sha256 rejected
    bad_ingest = client.post(
        "/cases/c1/evidence",
        json={"filename": "disk.bin", "content_b64": b64, "expected_sha256": "0" * 64},
        headers=headers,
    )
    assert bad_ingest.status_code == 400

    # Valid ingest
    r_ing = client.post(
        "/cases/c1/evidence",
        json={"filename": "disk.bin", "content_b64": b64, "expected_sha256": digest},
        headers=headers,
    )
    assert r_ing.status_code == 201
    ev_id = r_ing.json()["evidence_id"]
    assert r_ing.json()["sha256_hex"] == digest

    # Verify passes
    r_ver = client.post(f"/cases/c1/evidence/{ev_id}/verify", headers=headers)
    assert r_ver.status_code == 200
    assert r_ver.json()["passed"] is True

    # Tamper vault file -> verify fails
    rec = client.app.state.vault_store.get(ev_id)  # type: ignore[attr-defined]
    assert rec is not None
    rec.vault_path.write_bytes(b"tampered")
    r_ver2 = client.post(f"/cases/c1/evidence/{ev_id}/verify", headers=headers)
    assert r_ver2.status_code == 200
    assert r_ver2.json()["passed"] is False

    # Custody chain recorded all actions
    r_cust = client.get("/cases/c1/custody", headers=headers)
    assert r_cust.status_code == 200
    actions = [e["action"] for e in r_cust.json()]
    assert actions == ["CASE_CREATED", "EVIDENCE_INGESTED", "EVIDENCE_VERIFIED", "EVIDENCE_VERIFIED"]
