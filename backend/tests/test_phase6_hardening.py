"""Phase 6 hardening tests: authz isolation, tamper detection, and compliance drafts."""

import base64
import hashlib
import io
import subprocess
import sys
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import create_app


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    res = client.post("/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_phase6_authz_isolation_and_compliance_drafts(tmp_path: Path) -> None:
    app = create_app(vault_root=tmp_path / "vault")
    client = TestClient(app)
    alice = _login(client, "alice", "secret-pass")
    bob = _login(client, "bob", "viewer-pass")

    res = client.post("/cases", json={"case_id": "case-p6", "title": "Phase 6 Case"}, headers=alice)
    assert res.status_code == 201

    payload = b"evidence-bytes-p6"
    ev = client.post(
        "/cases/case-p6/evidence",
        json={
            "filename": "sysmon.evtx",
            "content_b64": base64.b64encode(payload).decode(),
            "expected_sha256": hashlib.sha256(payload).hexdigest(),
        },
        headers=alice,
    )
    assert ev.status_code == 201

    # Bob (non-member) must be denied on all Phase 5 & 6 endpoints
    assert client.get("/cases/case-p6/evidence", headers=bob).status_code == 403
    assert client.post("/cases/case-p6/reports/generate", json={}, headers=bob).status_code == 403
    assert client.post("/cases/case-p6/export", json={}, headers=bob).status_code == 403
    assert client.post("/cases/case-p6/compliance/bsa63-draft", headers=bob).status_code == 403
    assert client.post("/cases/case-p6/compliance/certin-draft", headers=bob).status_code == 403

    # Alice can generate DRAFT-only BSA §63 and CERT-In drafts
    bsa = client.post("/cases/case-p6/compliance/bsa63-draft", headers=alice)
    assert bsa.status_code == 200
    assert "DRAFT" in bsa.json()["banner"]
    assert "UNSIGNED" in bsa.json()["markdown"]

    certin = client.post("/cases/case-p6/compliance/certin-draft", headers=alice)
    assert certin.status_code == 200
    assert "DRAFT" in certin.json()["banner"]
    assert "UNSIGNED" in certin.json()["markdown"]


def test_phase6_tamper_detection_fails_offline_verifier(tmp_path: Path) -> None:
    app = create_app(vault_root=tmp_path / "vault")
    client = TestClient(app)
    alice = _login(client, "alice", "secret-pass")

    client.post("/cases", json={"case_id": "case-tamper", "title": "Tamper Test"}, headers=alice)
    exp = client.post("/cases/case-tamper/export", json={}, headers=alice)
    assert exp.status_code == 200

    extract_dir = tmp_path / "tampered_pkg"
    with zipfile.ZipFile(io.BytesIO(exp.content)) as zf:
        zf.extractall(extract_dir)

    # Tamper with report.md
    report_path = extract_dir / "report.md"
    report_path.write_text(report_path.read_text(encoding="utf-8") + "\nTAMPERED", encoding="utf-8")

    proc = subprocess.run(  # noqa: S603
        [sys.executable, str(extract_dir / "verify" / "refverify.py"), str(extract_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "VERIFICATION FAILED" in proc.stderr
