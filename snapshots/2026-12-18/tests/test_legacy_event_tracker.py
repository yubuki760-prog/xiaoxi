"""Active event context and updates must tolerate malformed list entries."""

from __future__ import annotations

import json
from typing import Any

from core.event_tracker import EventTracker


def _tracker(tmp_path):
    return EventTracker(str(tmp_path), log_callback=lambda *_a, **_k: None)


def test_load_filters_non_mapping_events(tmp_path):
    tracker = _tracker(tmp_path)
    tracker.active_events_path = str(tmp_path / "active_events.json")
    with open(tracker.active_events_path, "w", encoding="utf-8") as handle:
        json.dump([None, "bad", {"name": "事件甲", "progress": "初期"}], handle)

    events = tracker.load_active_events()

    assert events == [{"name": "事件甲", "progress": "初期"}]
    assert "事件甲" in tracker.get_breakpoint_context({})


def test_apply_updates_skips_blank_names_and_non_mapping_events(tmp_path):
    tracker = _tracker(tmp_path)
    events: list[Any] = [None, {"name": "甲", "progress": "初期"}]

    tracker._et_apply_updates(events, [
        {"name": "", "progress": "已解决"},
        {"name": "甲", "progress": "高潮"},
        {"progress": "初期"},
    ])

    assert len(events) == 2
    assert events[1]["progress"] == "高潮"


def test_seed_with_non_mapping_outline_returns_false(tmp_path):
    tracker = _tracker(tmp_path)
    events = []

    assert tracker._et_seed_event(None, events) is False
    assert events == []
