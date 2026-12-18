"""人物最后出现与时间线旧记录/重复 ID 的事实保护。"""
from __future__ import annotations

import json

from core.memory_projection_rebuild import _store_characters, _store_events


def _read_events(project):
    path = project / "system" / "timeline.json"
    return json.loads(path.read_text(encoding="utf-8"))["events"]


def test_out_of_order_older_chapter_does_not_rewrite_later_last_seen(tmp_path):
    _store_characters(tmp_path, 5, [{"name": "记者", "evidence": "第五章证据"}], "h5")
    _store_characters(tmp_path, 3, [{"name": "记者", "evidence": "第三章证据"}], "h3")

    path = tmp_path / "system" / "character_states.json"
    entry = json.loads(path.read_text(encoding="utf-8"))["characters"]["记者"]
    assert entry["chapter_last_seen"] == 5
    assert entry["last_source_hash"] == "h5"
    assert entry["last_evidence"] == "第五章证据"


def test_corrupt_existing_last_seen_does_not_block_newer_projection(tmp_path):
    path = tmp_path / "system" / "character_states.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"characters": {"记者": {"chapter_last_seen": "未知"}}}), encoding="utf-8")

    _store_characters(tmp_path, 2, [{"name": "记者", "evidence": "第二章"}], "h2")

    entry = json.loads(path.read_text(encoding="utf-8"))["characters"]["记者"]
    assert entry["chapter_last_seen"] == 2
    assert entry["last_source_hash"] == "h2"


def test_invalid_legacy_chapter_is_preserved_and_recorded(tmp_path):
    path = tmp_path / "system" / "timeline.json"
    path.parent.mkdir(parents=True)
    original = {"version": "2.0", "events": [{"event_id": "old-bad", "chapter": "未知"}]}
    path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")

    result = _store_events(tmp_path, [
        {"event_id": "ch002-e0001", "chapter": 2, "event": "新事件"},
    ])

    assert result["status"] == "current"
    events = _read_events(tmp_path)
    assert {event["event_id"] for event in events} == {"old-bad", "ch002-e0001"}
    quarantine = tmp_path / "system" / "memory_projections" / "timeline_invalid_records.json"
    records = json.loads(quarantine.read_text(encoding="utf-8"))["records"]
    assert records[0]["event_id"] == "old-bad"
    assert records[0]["chapter"] == "未知"


def _duplicate_batch():
    return [
        {"event_id": "same", "chapter": 2, "event": "事件A", "evidence": "A"},
        {"event_id": "same", "chapter": 3, "event": "事件B", "evidence": "B"},
    ]


def test_existing_same_id_different_event_is_not_overwritten(tmp_path):
    path = tmp_path / "system" / "timeline.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"events": [
        {"event_id": "same", "chapter": 1, "event": "旧事实", "evidence": "旧"},
    ]}), encoding="utf-8")

    _store_events(tmp_path, [
        {"event_id": "same", "chapter": 2, "event": "新事实", "evidence": "新"},
    ])

    events = _read_events(tmp_path)
    assert {event["event"] for event in events} == {"旧事实", "新事实"}
    assert len({event["event_id"] for event in events}) == 2


def test_duplicate_event_ids_are_unique_and_replay_idempotent(tmp_path):
    first = _store_events(tmp_path, _duplicate_batch())
    events = _read_events(tmp_path)
    assert first["count"] == 2
    assert len(events) == 2
    assert {event["event"] for event in events} == {"事件A", "事件B"}
    assert len({event["event_id"] for event in events}) == 2

    _store_events(tmp_path, _duplicate_batch())
    assert len(_read_events(tmp_path)) == 2
