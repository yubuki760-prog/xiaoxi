"""真实 TaskPlanner 对显式畸形计划阻断恢复并保留原件。"""
from __future__ import annotations

import json

import pytest

from core.task_plan_schema_guard import plan_validation_error
from core.task_planner import TaskPlanner


@pytest.mark.parametrize("field,value", [
    ("total_chapters", "很多"), ("total_chapters", -10), ("total_chapters", True),
    ("status", {}), ("progress", "not-a-container"), ("completed_chapters", "两章"),
    ("plan_revision", "abc"), ("project_dir", []), ("chapters", {}),
])
def test_explicit_malformed_fields_are_rejected(field, value):
    assert plan_validation_error({"task_id": "t1", field: value})


def test_legacy_missing_and_valid_values_remain_accepted():
    assert plan_validation_error({"task_id": "t1"}) == ""
    assert plan_validation_error({
        "task_id": "t1", "total_chapters": "40", "completed_chapters": 2,
        "plan_revision": 0, "status": "running", "progress": {},
        "chapters": [], "project_dir": "",
    }) == ""


def test_legacy_plan_without_new_fields_still_migrates(tmp_path):
    path = tmp_path / "system" / "task_plans" / "task-old.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"task_id": "task-old", "total_chapters": 12}), encoding="utf-8")

    plan = TaskPlanner(project_dir=str(tmp_path)).get_plan("task-old")

    assert plan["task_id"] == "task-old"
    assert plan["_plan_schema_version"] == 1


def test_get_plan_blocks_malformed_revision_and_preserves_file(tmp_path):
    path = tmp_path / "system" / "task_plans" / "task-bad.json"
    path.parent.mkdir(parents=True)
    original = {"task_id": "task-bad", "plan_revision": "abc", "total_chapters": 4}
    path.write_text(json.dumps(original), encoding="utf-8")
    planner = TaskPlanner(project_dir=str(tmp_path))

    assert planner.get_plan("task-bad") == {}
    report = planner.get_recovery_report()
    assert report["status"] == "RECOVERY_REQUIRED"
    assert report["code"] == "INVALID_PLAN"
    assert report["original_preserved"] is True
    assert json.loads(path.read_text(encoding="utf-8")) == original
