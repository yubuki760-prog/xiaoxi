"""Timeline task IDs must stay inside the dedicated timeline directory."""

from __future__ import annotations

import json
import os

import pytest

from core.timeline_manager import TimelineManager


@pytest.fixture
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr("core.timeline_manager.TASK_TRACKING_DIR", str(tmp_path / "tracking"))
    instance = TimelineManager(log_callback=lambda *_a, **_k: None)
    instance.timeline_dir = str(tmp_path / "timelines")
    os.makedirs(instance.timeline_dir, exist_ok=True)
    return instance


@pytest.mark.parametrize("task_id", ["../escape", "..\\escape", "a/b", "a\\b", ".."])
def test_save_rejects_path_separators(tmp_path, manager, task_id):
    outside = tmp_path / "escape.json"

    assert manager.save_timeline({"events": []}, task_id) is False

    assert not outside.exists()


def test_normal_task_id_round_trips(manager):
    assert manager.save_timeline({"title": "book", "events": []}, "task-001") is True

    loaded = manager.load_timeline("task-001")
    assert loaded is not None
    assert loaded["task_id"] == "task-001"


def test_update_recovers_non_list_events(manager):
    path = manager.timeline_dir + "/task-001.json"
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"task_id": "task-001", "events": {}}, handle)

    assert manager.update_timeline_event("task-001", 2, {"description": "new"}) is True

    loaded = manager.load_timeline("task-001")
    assert isinstance(loaded["events"], list)
    assert loaded["events"][0]["chapter"] == 2


def test_update_skips_non_mapping_events(manager):
    path = manager.timeline_dir + "/task-001.json"
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"task_id": "task-001", "events": [None, "bad"]}, handle)

    assert manager.update_timeline_event("task-001", 1, {"description": "new"}) is True

    loaded = manager.load_timeline("task-001")
    assert loaded["events"][-1]["chapter"] == 1


def test_update_rejects_non_mapping_new_event(manager):
    assert manager.save_timeline({"events": []}, "task-001") is True

    assert manager.update_timeline_event("task-001", 1, None) is False


def test_delete_rejects_parent_path(manager):
    assert manager.delete_timeline("../outside") is False
