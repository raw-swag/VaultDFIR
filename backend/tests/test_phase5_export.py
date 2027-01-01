"""Phase 5 tests: report generation, selective disclosure, and offline package verification."""

import base64
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import create_app


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post("/auth/login", json={"username": "alice", "password": "secret-pass"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_phase5_report_and_selective_export_offline_verify(tmp_path: Path) -> None:
    app = create_app(vault_root=tmp_path / "vault")
    client = TestClient(app)
    headers = _auth_headers(client)

    # Create case
    res = client.post(
        "/cases",
        json={"case_id": "case-p5", "title": "Phase 5 Export Case"},
        headers=headers,
    )
    assert res.status_code == 201

    # Ingest two evidence artifacts
    ev1_bytes = b"artifact-one-evtx-payload"
    ev2_bytes = b"artifact-two-secret-excluded"
    r1 = client.post(
        "/cases/case-p5/evidence",
        json={
            "filename": "included.evtx",
            "content_b64": base64.b64encode(ev1_bytes).decode(),
            "expected_sha256": hashlib.sha256(ev1_bytes).hexdigest(),
        },
        headers=headers,
    )
    assert r1.status_code == 201
    ev1_id = r1.json()["evidence_id"]

    r2 = client.post(
        "/cases/case-p5/evidence",
        json={
            "filename": "excluded.evtx",
            "content_b64": base64.b64encode(ev2_bytes).decode(),
            "expected_sha256": hashlib.sha256(ev2_bytes).hexdigest(),
        },
        headers=headers,
    )
    assert r2.status_code == 201
    ev2_id = r2.json()["evidence_id"]

    # Generate report with selective disclosure (only ev1_id)
    rep = client.post(
        "/cases/case-p5/reports/generate",
        json={"selected_evidence_ids": [ev1_id]},
        headers=headers,
    )
    assert rep.status_code == 200
    rep_data = rep.json()
    assert "included.evtx" in rep_data["markdown"]
    assert "excluded.evtx" not in rep_data["markdown"]
    assert "<html" in rep_data["html"]

    # Export package with selective disclosure (only ev1_id)
    exp = client.post(
        "/cases/case-p5/export",
        json={"selected_evidence_ids": [ev1_id]},
        headers=headers,
    )
    assert exp.status_code == 200
    assert exp.headers["content-type"] == "application/zip"

    extract_dir = tmp_path / "pkg"
    with zipfile.ZipFile(io.BytesIO(exp.content)) as zf:
        zf.extractall(extract_dir)

    manifest = json.loads((extract_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema"] == "vdf-export-package/1"
    assert manifest["selected_evidence_ids"] == [ev1_id]
    assert ev2_id not in json.dumps(manifest)

    # Run bundled offline verifier in a clean subprocess
    proc = subprocess.run(  # noqa: S603
        [sys.executable, str(extract_dir / "verify" / "refverify.py"), str(extract_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "VERIFICATION PASSED" in proc.stdout
