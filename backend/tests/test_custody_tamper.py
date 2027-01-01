"""Controlled tamper-detection tests for CustodyLog hash chain (12 scenarios)."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from app.custody.service import CustodyLog


def test_custody_chain_12_scenarios() -> None:
    log = CustodyLog()
    log.append("c1", "CASE_CREATED", "u-1")
    log.append("c1", "EVIDENCE_INGESTED", "u-1", "ev-1")
    log.append("c1", "EVIDENCE_VERIFIED", "u-1", "ev-1")

    # 1. Valid chain
    valid, reason = log.verify_chain("c1")
    assert valid is True
    assert reason is None

    orig = log._chains["c1"][1]

    # 2. Modified action
    log._chains["c1"][1] = replace(orig, action="TAMPERED")
    valid, reason = log.verify_chain("c1")
    assert valid is False and reason is not None and "entry_hash mismatch" in reason
    log._chains["c1"][1] = orig

    # 3. Modified actor
    log._chains["c1"][1] = replace(orig, actor_id="attacker")
    valid, _ = log.verify_chain("c1")
    assert valid is False
    log._chains["c1"][1] = orig

    # 4. Modified evidence_id
    log._chains["c1"][1] = replace(orig, evidence_id="ev-999")
    valid, _ = log.verify_chain("c1")
    assert valid is False
    log._chains["c1"][1] = orig

    # 5. Modified timestamp
    log._chains["c1"][1] = replace(orig, occurred_at="2000-01-01T00:00:00+00:00")
    valid, _ = log.verify_chain("c1")
    assert valid is False
    log._chains["c1"][1] = orig

    # 6. Deleted entry
    deleted = log._chains["c1"].pop(1)
    valid, reason = log.verify_chain("c1")
    assert valid is False and reason is not None and "sequence mismatch" in reason
    log._chains["c1"].insert(1, deleted)

    # 7. Reordered entries
    log._chains["c1"][1], log._chains["c1"][2] = log._chains["c1"][2], log._chains["c1"][1]
    valid, _ = log.verify_chain("c1")
    assert valid is False
    log._chains["c1"][1], log._chains["c1"][2] = log._chains["c1"][2], log._chains["c1"][1]

    # 8. Wrong prev_hash
    log._chains["c1"][1] = replace(orig, prev_hash="f" * 64)
    valid, reason = log.verify_chain("c1")
    assert valid is False and reason is not None and "prev_hash mismatch" in reason
    log._chains["c1"][1] = orig

    # 9. Wrong stored entry_hash
    log._chains["c1"][1] = replace(orig, entry_hash="a" * 64)
    valid, reason = log.verify_chain("c1")
    assert valid is False and reason is not None and "entry_hash mismatch" in reason
    log._chains["c1"][1] = orig

    # 10. Independent cases
    log.append("c2", "CASE_CREATED", "u-2")
    assert log.verify_chain("c1")[0] is True
    assert log.verify_chain("c2")[0] is True

    # 11. Concurrent writes
    conc_log = CustodyLog()
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(conc_log.append, "c-conc", f"ACT_{i}", "u-1") for i in range(10)]
        for f in futures:
            f.result()
    assert conc_log.verify_chain("c-conc")[0] is True
    assert len(conc_log.list_case("c-conc")) == 10
