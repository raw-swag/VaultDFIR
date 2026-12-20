"""Deterministic and heuristic event correlation rules (doc 06 §6)."""

from __future__ import annotations

import hashlib

from app.forensics.schema import EventLink, NormalizedEvent

RULE_VERSION = "1.0.0"
_SYSMON_CHILD_CODES = {3, 7, 8, 10, 11, 12, 13, 14, 22}
_LOGON_LINKED_CODES = {4634, 4672, 4688}
_TWO_SECONDS_NS = 2_000_000_000


def _link_id(case_id: str, rule_id: str, src_uid: str, dst_uid: str) -> str:
    material = f"{case_id}|{rule_id}|{src_uid}|{dst_uid}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def correlate_events(case_id: str, events: list[NormalizedEvent]) -> list[EventLink]:
    """Run R-PROC-01, R-PROC-02, R-LOGON-01, R-PROC-03, and R-USER-01 over case events."""
    links: list[EventLink] = []
    seen_ids: set[str] = set()

    def add_link(
        *,
        src_uid: str,
        dst_uid: str,
        link_type: str,
        rule_id: str,
        method: str,
        details: dict[str, object] | None = None,
    ) -> None:
        if src_uid == dst_uid:
            return
        lid = _link_id(case_id, rule_id, src_uid, dst_uid)
        if lid in seen_ids:
            return
        seen_ids.add(lid)
        links.append(
            EventLink(
                link_id=lid,
                case_id=case_id,
                src_event_uid=src_uid,
                dst_event_uid=dst_uid,
                link_type=link_type,
                rule_id=rule_id,
                rule_version=RULE_VERSION,
                method=method,  # type: ignore[arg-type]
                details=details or {},
            )
        )

    sysmon_proc_by_guid: dict[str, NormalizedEvent] = {}
    sysmon_1_events: list[NormalizedEvent] = []
    sec_4624_by_logon: dict[tuple[str, str], NormalizedEvent] = {}
    sec_4688_events: list[NormalizedEvent] = []
    by_user_key: dict[str, list[NormalizedEvent]] = {}

    for ev in events:
        if ev.event_code == 1 and ev.process_guid:
            sysmon_proc_by_guid[ev.process_guid] = ev
            sysmon_1_events.append(ev)
        elif ev.event_code == 4624 and ev.logon_id:
            sec_4624_by_logon[(ev.host, ev.logon_id)] = ev
        elif ev.event_code == 4688:
            sec_4688_events.append(ev)

        user_key = ev.user_sid or ev.user_name
        if user_key:
            by_user_key.setdefault(user_key, []).append(ev)

    # R-PROC-01: Sysmon 1 parent -> child
    for ev in sysmon_1_events:
        if ev.parent_process_guid and ev.parent_process_guid in sysmon_proc_by_guid:
            parent = sysmon_proc_by_guid[ev.parent_process_guid]
            add_link(
                src_uid=parent.event_uid,
                dst_uid=ev.event_uid,
                link_type="process_spawn",
                rule_id="R-PROC-01",
                method="deterministic",
                details={"parent_guid": ev.parent_process_guid, "child_guid": ev.process_guid},
            )

    # R-PROC-02: Sysmon 3/7/8/10/11/12-14/22 -> Sysmon 1
    for ev in events:
        if ev.event_code in _SYSMON_CHILD_CODES and ev.process_guid:
            proc = sysmon_proc_by_guid.get(ev.process_guid)
            if proc is not None:
                add_link(
                    src_uid=proc.event_uid,
                    dst_uid=ev.event_uid,
                    link_type="process_activity",
                    rule_id="R-PROC-02",
                    method="deterministic",
                    details={"process_guid": ev.process_guid, "event_code": ev.event_code},
                )

    # R-LOGON-01: 4624 <-> 4634/4672/4688
    for ev in events:
        if ev.event_code in _LOGON_LINKED_CODES and ev.logon_id:
            logon = sec_4624_by_logon.get((ev.host, ev.logon_id))
            if logon is not None:
                add_link(
                    src_uid=logon.event_uid,
                    dst_uid=ev.event_uid,
                    link_type="logon_session",
                    rule_id="R-LOGON-01",
                    method="deterministic",
                    details={"logon_id": ev.logon_id, "host": ev.host},
                )

    # R-PROC-03: Security 4688 <-> Sysmon 1 (heuristic: host + pid + image + +-2s)
    for s4688 in sec_4688_events:
        if s4688.process_id is None or not s4688.process_image:
            continue
        for s1 in sysmon_1_events:
            if (
                s1.host == s4688.host
                and s1.process_id == s4688.process_id
                and s1.process_image
                and s1.process_image.lower() == s4688.process_image.lower()
                and abs(s1.ts_ns - s4688.ts_ns) <= _TWO_SECONDS_NS
            ):
                add_link(
                    src_uid=s4688.event_uid,
                    dst_uid=s1.event_uid,
                    link_type="process_corroboration",
                    rule_id="R-PROC-03",
                    method="heuristic",
                    details={"pid": s4688.process_id, "image": s4688.process_image},
                )

    # R-USER-01: same user SID/name across events (chain consecutive events)
    for user_key, user_events in by_user_key.items():
        ordered = sorted(user_events, key=lambda e: (e.ts_ns, e.event_uid))
        for a, b in zip(ordered, ordered[1:], strict=False):
            add_link(
                src_uid=a.event_uid,
                dst_uid=b.event_uid,
                link_type="same_user",
                rule_id="R-USER-01",
                method="deterministic",
                details={"user_key": user_key},
            )

    return links
