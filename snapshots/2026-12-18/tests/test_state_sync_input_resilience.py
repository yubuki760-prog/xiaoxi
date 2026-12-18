"""P369: 统一状态总线对坏优先级、坏时间线与坏分页参数安全。"""
from __future__ import annotations

import json

from core.unified_state_sync import TimelineEvent, UnifiedStateSync


def _bus(tmp_path, monkeypatch):
    bus = UnifiedStateSync()
    monkeypatch.setattr(bus, "_setting_priority_file", str(tmp_path / "priorities.json"))
    monkeypatch.setattr(bus, "_timeline_file", str(tmp_path / "timeline.jsonl"))
    return bus


def test_priority_load_skips_bad_rows_keeps_valid(tmp_path, monkeypatch):
    path = tmp_path / "priorities.json"
    path.write_text(json.dumps({
        "good": 7, "numeric": "3", "bad": None, "bad_text": "x",
        "list": [], "float": 2.9, "bool": True,
    }), encoding="utf-8")
    bus = _bus(tmp_path, monkeypatch)
    bus._setting_priority_file = str(path)
    bus._load_setting_priority_cache()
    assert bus.get_setting_priority("good") == 7
    assert bus.get_setting_priority("numeric") == 3
    assert bus.get_setting_priority("float") == 2
    assert "bad" not in bus._setting_priority_cache
    assert "bad_text" not in bus._setting_priority_cache
    assert "list" not in bus._setting_priority_cache


def test_priority_set_and_batch_bad_values_do_not_abort(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    bus._flush_setting_priority_cache = lambda force=False: None
    bus._notify_setting_priority_changed = lambda *args: None
    bus.set_setting_priority("a", None)
    bus.set_setting_priority("a", "bad")
    assert "a" not in bus._setting_priority_cache
    bus.set_setting_priority("a", "8")
    assert bus.get_setting_priority("a") == 8
    bus.batch_set_setting_priorities({"b": 4, "c": None, "d": "bad", "e": "6"})
    assert bus.get_setting_priority("b") == 4
    assert bus.get_setting_priority("e") == 6
    assert "c" not in bus._setting_priority_cache
    assert "d" not in bus._setting_priority_cache


def test_timeline_event_bad_data_and_unknown_fields():
    event = TimelineEvent.from_dict({"event_type": "x", "data": None, "unknown": 1})
    assert event.data == {}
    event = TimelineEvent.from_dict(None)
    assert event.data == {}
    assert isinstance(event.to_dict(), dict)


def test_append_timeline_bad_data_normalized(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    bus._notify_timeline_event = lambda event: None
    event = bus.append_timeline_event(None, data=["bad"], source=None)
    assert event.event_type == ""
    assert event.data == {}
    assert event.source == ""


def test_timeline_bad_limit_offset_and_event_rows(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    bus._timeline = [
        TimelineEvent(event_id="1", event_type="a"),
        None,
        TimelineEvent(event_id="2", event_type="b"),
    ]
    assert len(bus.get_timeline(limit=None, offset=None)) == 2
    assert len(bus.get_timeline(limit=-1, offset=-5)) == 2
    assert bus.get_timeline_count() == 2
    assert bus.get_timeline_count(event_type="a") == 1


def test_timeline_load_non_dict_line_skipped(tmp_path, monkeypatch):
    path = tmp_path / "timeline.jsonl"
    path.write_text('[]\n{"event_type":"ok","data":{}}\n{\n', encoding="utf-8")
    bus = _bus(tmp_path, monkeypatch)
    bus._timeline_file = str(path)
    bus._load_timeline()
    assert len(bus._timeline) == 1
    assert bus._timeline[0].event_type == "ok"
