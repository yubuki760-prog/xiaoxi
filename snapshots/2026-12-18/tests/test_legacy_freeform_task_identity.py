"""Freeform task persistence must preserve valid data and contain task IDs."""

from __future__ import annotations

import json
from typing import Any

import pytest

from core.freeform_task_models import (
    FreeformTask,
    TaskContext,
    TaskExecutionPlan,
    TaskStatus,
    TaskType,
)


def test_valid_nested_task_roundtrip_preserves_semantics() -> None:
    task = FreeformTask.from_dict({
        "task_id": "task-1",
        "task_type": "续写",
        "status": "paused",
        "priority": 2,
        "context": {"active_characters": ["林川"]},
        "execution_plan": {
            "execution_mode": "先规划后生成",
            "sub_tasks": [{"sub_task_id": "sub-1", "title": "核查"}],
        },
        "result": {"generated_content": "草稿"},
    })

    payload = task.to_dict()
    restored = FreeformTask.from_dict(payload)

    assert restored.task_type is TaskType.CONTINUATION
    assert restored.status is TaskStatus.PAUSED
    assert isinstance(restored.context, TaskContext)
    assert restored.context.active_characters == ["林川"]
    assert restored.execution_plan is not None
    assert restored.execution_plan.sub_tasks[0].title == "核查"
    assert restored.result is not None
    assert restored.result.generated_content == "草稿"


@pytest.mark.parametrize(("field", "value"), [
    ("task_type", "not-a-task-type"),
    ("status", "not-a-status"),
    ("context", []),
    ("execution_plan", []),
    ("result", []),
])
def test_invalid_nested_enum_and_payload_are_rejected(field: str, value: Any) -> None:
    with pytest.raises((ValueError, TypeError)):
        FreeformTask.from_dict({"task_id": "task-1", field: value})


def test_numeric_enum_does_not_load_then_crash_on_save() -> None:
    with pytest.raises(ValueError, match="task_type"):
        FreeformTask.from_dict({"task_id": "task-1", "task_type": 7})
    with pytest.raises(ValueError, match="execution_mode"):
        TaskExecutionPlan.from_dict({"execution_mode": 7})


def test_import_task_id_cannot_escape_task_directory(tmp_path) -> None:
    from core.freeform_task_planner import FreeformTaskPlanner

    planner = FreeformTaskPlanner()
    planner._tasks_dir = tmp_path / "tasks"
    planner._tasks_dir.mkdir()
    outside = tmp_path / "outside.json"
    task_id = "../../../outside"
    payload = {"task_id": task_id, "title": "恶意身份"}

    result = planner.import_task_data(json.dumps(payload))

    assert result is None
    assert not outside.exists()
    assert list(planner._tasks_dir.glob("*.json")) == []


def test_save_and_delete_reject_path_like_task_id(tmp_path) -> None:
    from core.freeform_task_planner import FreeformTaskPlanner

    planner = FreeformTaskPlanner()
    planner._tasks_dir = tmp_path / "tasks"
    planner._tasks_dir.mkdir()
    task = FreeformTask(task_id="../outside", status=TaskStatus.COMPLETED)
    task.completed_at = "2020-01-01T00:00:00+00:00"
    planner._tasks[task.task_id] = task

    planner._save_task(task)
    cleaned = planner.cleanup_completed_tasks(max_age_hours=1)

    assert cleaned == 0
    assert not (tmp_path / "outside.json").exists()
