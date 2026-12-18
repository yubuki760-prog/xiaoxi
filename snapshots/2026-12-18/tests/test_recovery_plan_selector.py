"""恢复计划选择：PPM 包装中的非对象任务不得阻断合法活动任务。"""

import json

from core.ai_controller_recovery_support import (
    _load_task_plan_dict,
    _recover_task_from_outline_unwrap_ppm,
)


def test_load_plan_skips_non_object_entries_before_active_task(tmp_path):
    path = tmp_path / "task_plan_state.json"
    path.write_text(json.dumps({
        "tasks": [None, "broken", {"task_id": "t-ok", "status": "in_progress"}],
    }), encoding="utf-8")

    plan = _load_task_plan_dict(str(path))

    assert plan is not None
    assert plan["task_id"] == "t-ok"
    assert plan["status"] == "in_progress"


def test_outline_unwrap_ignores_non_object_tasks_and_falls_back_safely():
    plan = {
        "task_id": "wrapper",
        "tasks": [42, {"task_id": "t-outline", "status": "outline_generated"}],
    }

    unwrapped = _recover_task_from_outline_unwrap_ppm(plan)

    assert unwrapped["task_id"] == "t-outline"
    assert unwrapped["status"] == "outline_generated"


def test_outline_unwrap_with_only_bad_entries_keeps_wrapper():
    plan = {"task_id": "wrapper", "status": "planned", "tasks": [None, "bad"]}

    assert _recover_task_from_outline_unwrap_ppm(plan)["task_id"] == "wrapper"
