"""Deterministic retrieval planner, budgeting, and sanitised evidence-card builder."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from app.forensics.schema import NormalizedEvent
from app.timeline.service import TimelineStore

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_untrusted_text(value: str, max_len: int = 500) -> str:
    """Strip control chars, neutralise delimiter-like sequences, and cap length."""
    cleaned = _CONTROL_CHARS_RE.sub("", value)
    cleaned = cleaned.replace("<<<", "< < <").replace(">>>", "> > >").replace('"""', '\\"\\"\\"')
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len] + "...[truncated]"
    return cleaned


@dataclass(frozen=True)
class RetrievalBundle:
    events: list[NormalizedEvent]
    alias_map: dict[str, NormalizedEvent]
    reverse_alias_map: dict[str, str]
    context_text: str
    context_truncated: bool
    dropped_count: int
    input_sha256: str


def build_retrieval_bundle(
    timeline: TimelineStore,
    case_id: str,
    *,
    q: str | None = None,
    host: str | None = None,
    event_code: int | None = None,
    max_events: int = 30,
) -> RetrievalBundle:
    """Deterministically retrieve, expand via event_links, budget, and build evidence cards."""
    page = timeline.query(case_id, q=q, host=host, event_code=event_code, limit=max_events * 2)
    primary = list(page.items)

    # Expand 1-hop via deterministic/heuristic event_links
    seen_uids = {e.event_uid for e in primary}
    expanded: list[NormalizedEvent] = list(primary)
    for ev in primary:
        for lk in timeline.list_links(case_id, ev.event_uid):
            other_uid = lk.dst_event_uid if lk.src_event_uid == ev.event_uid else lk.src_event_uid
            if other_uid not in seen_uids:
                other = timeline.get_event(case_id, other_uid)
                if other is not None:
                    seen_uids.add(other_uid)
                    expanded.append(other)

    total = len(expanded)
    truncated = total > max_events
    dropped = max(0, total - max_events)
    budgeted = expanded[:max_events]

    alias_map: dict[str, NormalizedEvent] = {}
    reverse_alias_map: dict[str, str] = {}
    cards: list[str] = []

    for idx, ev in enumerate(budgeted, start=1):
        alias = f"E{idx}"
        alias_map[alias] = ev
        reverse_alias_map[ev.event_uid] = alias
        ts_str = ev.ts_utc.isoformat().replace("+00:00", "Z")
        parts = [
            f"<<<EVIDENCE id={alias}>>> host={sanitize_untrusted_text(ev.host, 80)} "
            f"time={ts_str} code={sanitize_untrusted_text(ev.channel, 60)}:{ev.event_code}"
        ]
        if ev.process_image:
            parts.append(f"image={sanitize_untrusted_text(ev.process_image, 200)}")
        if ev.parent_image:
            parts.append(f"parent={sanitize_untrusted_text(ev.parent_image, 200)}")
        if ev.user_name:
            parts.append(f"user={sanitize_untrusted_text(ev.user_name, 100)}")
        if ev.command_line:
            parts.append(f'cmdline="""{sanitize_untrusted_text(ev.command_line, 400)}"""')
        if ev.file_path:
            parts.append(f"file={sanitize_untrusted_text(ev.file_path, 200)}")
        parts.append(f"<<<END {alias}>>>")
        cards.append("\n".join(parts))

    if truncated:
        cards.append(f"[NOTE: context_truncated=true, dropped={dropped} events]")

    context_text = "\n\n".join(cards)
    spec_payload = json.dumps(
        {
            "case_id": case_id,
            "q": q,
            "host": host,
            "event_code": event_code,
            "event_uids": [e.event_uid for e in budgeted],
        },
        sort_keys=True,
    )
    input_sha256 = hashlib.sha256(spec_payload.encode("utf-8")).hexdigest()

    return RetrievalBundle(
        events=budgeted,
        alias_map=alias_map,
        reverse_alias_map=reverse_alias_map,
        context_text=context_text,
        context_truncated=truncated,
        dropped_count=dropped,
        input_sha256=input_sha256,
    )
