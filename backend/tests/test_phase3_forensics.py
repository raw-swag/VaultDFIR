"""Phase 3 tests: golden normalizers, correlation, reproducibility, SAT-05, and API."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import create_app


def _make_lab_evtx(records: list[dict[str, object]]) -> bytes:
    lines = ["# VDF-EVTX-JSONL/1"]
    for rec in records:
        lines.append(json.dumps(rec))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _sample_records() -> list[dict[str, object]]:
    return [
        {
            "record_id": 1,
            "timestamp_raw": "2026-12-20T10:00:00.000000Z",
            "channel": "Security",
            "provider": "Microsoft-Windows-Security-Auditing",
            "event_code": 4624,
            "host": "WIN-LAB-01",
            "data": {
                "Event": {
                    "EventData": {
                        "TargetUserName": "alice",
                        "TargetUserSid": "S-1-5-21-1001",
                        "TargetLogonId": "0x1a2b3c",
                        "IpAddress": "10.0.0.5",
                        "IpPort": "51234",
                    }
                }
            },
        },
        {
            "record_id": 2,
            "timestamp_raw": "2026-12-20T10:00:01.000000Z",
            "channel": "Security",
            "provider": "Microsoft-Windows-Security-Auditing",
            "event_code": 4688,
            "host": "WIN-LAB-01",
            "data": {
                "Event": {
                    "EventData": {
                        "SubjectUserName": "alice",
                        "SubjectUserSid": "S-1-5-21-1001",
                        "SubjectLogonId": "0x1a2b3c",
                        "NewProcessId": "0x4d2",
                        "NewProcessName": "C:\\Windows\\System32\\cmd.exe",
                        "ParentProcessName": "C:\\Windows\\explorer.exe",
                        "CommandLine": "cmd.exe /c whoami",
                    }
                }
            },
        },
        {
            "record_id": 3,
            "timestamp_raw": "2026-12-20T10:00:01.500000Z",
            "channel": "Microsoft-Windows-Sysmon/Operational",
            "provider": "Microsoft-Windows-Sysmon",
            "event_code": 1,
            "host": "WIN-LAB-01",
            "data": {
                "Event": {
                    "EventData": {
                        "UtcTime": "2026-12-20 10:00:01.500",
                        "User": "WIN-LAB-01\\alice",
                        "ProcessGuid": "{11111111-1111-1111-1111-111111111111}",
                        "ProcessId": "1234",
                        "Image": "C:\\Windows\\System32\\cmd.exe",
                        "ParentProcessGuid": "{00000000-0000-0000-0000-000000000001}",
                        "ParentImage": "C:\\Windows\\explorer.exe",
                        "CommandLine": "cmd.exe /c whoami",
                        "Hashes": "SHA256=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                    }
                }
            },
        },
        {
            "record_id": 4,
            "timestamp_raw": "2026-12-20T10:00:02.000000Z",
            "channel": "Microsoft-Windows-Sysmon/Operational",
            "provider": "Microsoft-Windows-Sysmon",
            "event_code": 3,
            "host": "WIN-LAB-01",
            "data": {
                "Event": {
                    "EventData": {
                        "UtcTime": "2026-12-20 10:00:02.000",
                        "User": "WIN-LAB-01\\alice",
                        "ProcessGuid": "{11111111-1111-1111-1111-111111111111}",
                        "ProcessId": "1234",
                        "Image": "C:\\Windows\\System32\\cmd.exe",
                        "SourceIp": "10.0.0.10",
                        "SourcePort": "49152",
                        "DestinationIp": "93.184.216.34",
                        "DestinationPort": "443",
                        "Protocol": "tcp",
                    }
                }
            },
        },
        {
            "record_id": 5,
            "timestamp_raw": "2026-12-20T10:00:03.000000Z",
            "channel": "Microsoft-Windows-PowerShell/Operational",
            "provider": "Microsoft-Windows-PowerShell",
            "event_code": 4104,
            "host": "WIN-LAB-01",
            "data": {
                "Event": {
                    "EventData": {
                        "ScriptBlockText": "Invoke-WebRequest https://example.invalid",
                        "Path": "C:\\temp\\run.ps1",
                        "UserId": "S-1-5-21-1001",
                    }
                }
            },
        },
        {
            "record_id": 6,
            "timestamp_raw": "2026-12-20T10:00:04.000000Z",
            "channel": "Security",
            "provider": "Microsoft-Windows-Security-Auditing",
            "event_code": 1102,
            "host": "WIN-LAB-01",
            "data": {"Event": {"EventData": {"SubjectUserName": "alice"}}},
        },
    ]


def _setup_client(tmp_path: Path) -> tuple[TestClient, dict[str, str]]:
    app = create_app(vault_root=tmp_path / "vault")
    app.state.auth_store.create_user("u-inv", "alice", "secret-pass", "investigator")
    client = TestClient(app)
    resp = client.post("/auth/login", json={"username": "alice", "password": "secret-pass"})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


def test_phase3_parse_timeline_correlation_and_source_inspector(tmp_path: Path) -> None:
    client, headers = _setup_client(tmp_path)

    assert client.post("/cases", json={"case_id": "case-p3", "title": "P3"}, headers=headers).status_code == 201

    blob = _make_lab_evtx(_sample_records())
    ing = client.post(
        "/cases/case-p3/evidence",
        json={"filename": "lab.evtx.jsonl", "content_b64": base64.b64encode(blob).decode()},
        headers=headers,
    )
    assert ing.status_code == 201
    ev_id = ing.json()["evidence_id"]

    assert client.post(f"/cases/case-p3/evidence/{ev_id}/verify", headers=headers).json()["passed"] is True

    parse_resp = client.post(f"/cases/case-p3/evidence/{ev_id}/parse", headers=headers)
    assert parse_resp.status_code == 200
    run = parse_resp.json()
    assert run["status"] == "completed"
    assert run["record_count"] == 6
    assert run["event_count"] == 6
    assert run["record_tree_root"] is not None

    # Reproducibility: re-parse produces identical record_tree_root and event_uids
    parse_resp2 = client.post(f"/cases/case-p3/evidence/{ev_id}/parse", headers=headers)
    assert parse_resp2.status_code == 200
    assert parse_resp2.json()["record_tree_root"] == run["record_tree_root"]

    # Timeline query + keyset pagination
    tl_page1 = client.get("/cases/case-p3/timeline?limit=3", headers=headers)
    assert tl_page1.status_code == 200
    p1 = tl_page1.json()
    assert len(p1["items"]) == 3
    assert p1["next_cursor"] is not None

    cur = p1["next_cursor"]
    tl_page2 = client.get(
        f"/cases/case-p3/timeline?limit=10&cursor_ts_ns={cur['ts_ns']}&cursor_event_uid={cur['event_uid']}",
        headers=headers,
    )
    assert tl_page2.status_code == 200
    assert len(tl_page2.json()["items"]) == 3
    assert tl_page2.json()["next_cursor"] is None

    # FTS search
    search = client.get("/cases/case-p3/timeline?q=Invoke-WebRequest", headers=headers)
    assert search.status_code == 200
    assert len(search.json()["items"]) == 1
    assert search.json()["items"][0]["event_code"] == 4104

    # Source inspector
    first_uid = p1["items"][0]["event_uid"]
    src = client.get(f"/cases/case-p3/events/{first_uid}/source", headers=headers)
    assert src.status_code == 200
    assert src.json()["verified"] is True

    # Correlation links (R-LOGON-01, R-PROC-02, R-PROC-03, R-USER-01)
    sysmon1_uid = p1["items"][2]["event_uid"]
    links = client.get(f"/cases/case-p3/events/{sysmon1_uid}/links", headers=headers).json()
    rule_ids = {lk["rule_id"] for lk in links}
    assert "R-PROC-02" in rule_ids
    assert "R-PROC-03" in rule_ids

    # Custody log includes PARSE_RUN_COMPLETED
    custody = client.get("/cases/case-p3/custody", headers=headers).json()
    assert any(c["action"] == "PARSE_RUN_COMPLETED" for c in custody)


def test_phase3_sat05_malformed_and_unsupported(tmp_path: Path) -> None:
    client, headers = _setup_client(tmp_path)
    client.post("/cases", json={"case_id": "case-sat05", "title": "SAT05"}, headers=headers)

    # 1. Unsupported binary
    ing1 = client.post(
        "/cases/case-sat05/evidence",
        json={"filename": "random.bin", "content_b64": base64.b64encode(b"NOT_EVTX_DATA").decode()},
        headers=headers,
    )
    ev1 = ing1.json()["evidence_id"]
    r1 = client.post(f"/cases/case-sat05/evidence/{ev1}/parse", headers=headers).json()
    assert r1["status"] == "unsupported"
    assert client.post(f"/cases/case-sat05/evidence/{ev1}/verify", headers=headers).json()["passed"] is True

    # 2. Malformed record inside lab EVTX -> partial, worker does not crash, evidence untouched
    bad_blob = b"# VDF-EVTX-JSONL/1\n{not valid json\n" + json.dumps(_sample_records()[0]).encode() + b"\n"
    ing2 = client.post(
        "/cases/case-sat05/evidence",
        json={"filename": "corrupt.evtx.jsonl", "content_b64": base64.b64encode(bad_blob).decode()},
        headers=headers,
    )
    ev2 = ing2.json()["evidence_id"]
    r2 = client.post(f"/cases/case-sat05/evidence/{ev2}/parse", headers=headers).json()
    assert r2["status"] == "partial"
    assert r2["record_count"] == 1
    assert r2["diagnostic_count"] >= 1
    assert client.post(f"/cases/case-sat05/evidence/{ev2}/verify", headers=headers).json()["passed"] is True
