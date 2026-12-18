"""旧任务 JSON 的坏容器/缺字段不得阻断任务切换与上下文生成。"""
from __future__ import annotations

import json

from core import task_tracker as tt


class _NoInitTracker(tt.TaskTracker):
    def __init__(self, tasks_file):
        self.tasks_file = str(tasks_file)
        self.current_task = None
        self.log_callback = None


def _write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_active_tasks_filters_bad_rows_and_switch_normalizes_fields(tmp_path):
    path = tmp_path / "active.json"
    _write(path, {"active_tasks": [
        "bad", None,
        {"id": "t1", "name": "旧任务"},
        {"id": "t2", "name": "完整任务", "chapters": [], "inspiration_log": []},
    ]})
    tracker = _NoInitTracker(path)

    tasks = tracker.get_active_tasks()
    assert [task["id"] for task in tasks] == ["t1", "t2"]
    assert tracker.switch_task("t1") is True
    assert tracker.current_task["chapters"] == []
    assert tracker.current_task["inspiration_log"] == []
    assert "旧任务" in tracker.get_task_context()


def test_non_list_active_container_returns_empty(tmp_path):
    path = tmp_path / "active.json"
    _write(path, {"active_tasks": "bad"})
    tracker = _NoInitTracker(path)

    assert tracker.get_active_tasks() == []
    assert tracker.switch_task("missing") is False


def test_legacy_task_chapter_and_inspiration_updates_are_normalized(tmp_path):
    path = tmp_path / "active.json"
    _write(path, {"active_tasks": [{"id": "t1", "name": "旧任务"}]})
    tracker = _NoInitTracker(path)
    tracker._atomic_write_json = lambda filepath, data: path.write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8",
    )
    assert tracker.switch_task("t1") is True

    result = tracker.update_chapter(1, "真实章节正文")
    assert result["success"] is True
    assert tracker.add_inspiration("新灵感") is True
    assert tracker.current_task["current_chapter"] == 2
    assert len(tracker.current_task["chapters"]) == 1
    assert len(tracker.current_task["inspiration_log"]) == 1


def test_previous_summaries_skips_bad_chapter_values_and_non_list(tmp_path):
    path = tmp_path / "active.json"
    tracker = _NoInitTracker(path)
    tracker.current_task = {"chapter_summaries": [
        "bad", None, {"chapter": "bad"}, {"chapter": 1, "summary": "前情"},
    ]}

    rows = tracker.get_previous_chapters_summary(3)
    assert rows == [{"chapter": 1, "summary": "前情"}]
