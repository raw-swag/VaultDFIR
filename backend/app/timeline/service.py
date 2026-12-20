"""Timeline query, FTS-style search, structured filtering, and keyset pagination."""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.forensics.schema import EventLink, NormalizedEvent


@dataclass(frozen=True)
class TimelinePage:
    items: list[NormalizedEvent]
    next_cursor: tuple[int, str] | None
    clock_skew_unknown: bool


class TimelineStore:
    """In-memory timeline & correlation index (mirrors Postgres schema 002_phase3_forensics)."""

    def __init__(self) -> None:
        self._events_by_case: dict[str, dict[str, NormalizedEvent]] = {}
        self._links_by_case: dict[str, list[EventLink]] = {}

    def add_events(self, case_id: str, events: list[NormalizedEvent]) -> None:
        bucket = self._events_by_case.setdefault(case_id, {})
        for ev in events:
            bucket[ev.event_uid] = ev

    def set_links(self, case_id: str, links: list[EventLink]) -> None:
        self._links_by_case[case_id] = list(links)

    def get_event(self, case_id: str, event_uid: str) -> NormalizedEvent | None:
        return self._events_by_case.get(case_id, {}).get(event_uid)

    def list_case_events(self, case_id: str) -> list[NormalizedEvent]:
        return sorted(
            self._events_by_case.get(case_id, {}).values(),
            key=lambda e: (e.ts_ns, e.artifact_id, e.record_id, e.event_uid),
        )

    def list_links(self, case_id: str, event_uid: str | None = None) -> list[EventLink]:
        links = self._links_by_case.get(case_id, [])
        if event_uid is None:
            return list(links)
        return [
            lk for lk in links if lk.src_event_uid == event_uid or lk.dst_event_uid == event_uid
        ]

    def query(
        self,
        case_id: str,
        *,
        q: str | None = None,
        host: str | None = None,
        user: str | None = None,
        event_code: int | None = None,
        severity: str | None = None,
        ts_from_ns: int | None = None,
        ts_to_ns: int | None = None,
        cursor_ts_ns: int | None = None,
        cursor_event_uid: str | None = None,
        limit: int = 50,
    ) -> TimelinePage:
        all_events = self.list_case_events(case_id)
        hosts = {e.host for e in all_events if e.host}
        clock_skew_unknown = len(hosts) > 1

        filtered: list[NormalizedEvent] = []
        q_lower = q.lower().strip() if q else None
        for ev in all_events:
            if host and ev.host.lower() != host.lower():
                continue
            if user and (ev.user_name or "").lower() != user.lower():
                continue
            if event_code is not None and ev.event_code != event_code:
                continue
            if severity and ev.severity != severity:
                continue
            if ts_from_ns is not None and ev.ts_ns < ts_from_ns:
                continue
            if ts_to_ns is not None and ev.ts_ns > ts_to_ns:
                continue
            if q_lower:
                haystack = " ".join(
                    [
                        ev.command_line or "",
                        ev.process_image or "",
                        ev.file_path or "",
                        ev.registry_key or "",
                        ev.user_name or "",
                        ev.host,
                        json.dumps(ev.fields, sort_keys=True),
                    ]
                ).lower()
                if q_lower not in haystack:
                    continue
            if cursor_ts_ns is not None and cursor_event_uid is not None:
                if (ev.ts_ns, ev.event_uid) <= (cursor_ts_ns, cursor_event_uid):
                    continue
            filtered.append(ev)

        page_items = filtered[:limit]
        next_cursor: tuple[int, str] | None = None
        if len(filtered) > limit and page_items:
            last = page_items[-1]
            next_cursor = (last.ts_ns, last.event_uid)

        return TimelinePage(
            items=page_items,
            next_cursor=next_cursor,
            clock_skew_unknown=clock_skew_unknown,
        )
