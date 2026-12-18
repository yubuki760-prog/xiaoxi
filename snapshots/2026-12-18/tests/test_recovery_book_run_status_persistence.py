"""恢复任务时把 BookRun 交付状态经 TaskPlanner 持久化，避免每次重启仍是旧状态。"""
from __future__ import annotations

import json
from pathlib import Path

from core.ai_controller_recovery_support import _recover_task_from_outline_plan_hit


class _Planner:
    def __init__(self):
        self.calls = []

    def update_plan_status(self, task_id, status, extra=None):
        self.calls.append((task_id, status, extra))


class _Controller:
    def __init__(self):
        self.task_planner = _Planner()
        self.current_project_id = "project"
        self.messages = []

    def _log(self, message, **_kwargs):
        self.messages.append(str(message))


def test_recovery_persists_partial_instead_of_returning_only_memory_projection(tmp_path: Path):
    from core.task_planner import TaskPlanner

    plans_dir = tmp_path / "system" / "task_plans"
    plans_dir.mkdir(parents=True)
    plan_path = plans_dir / "t1.json"
    plan_path.write_text(json.dumps({
        "task_id": "t1", "status": "outline_generated", "project_dir": str(tmp_path),
    }), encoding="utf-8")
    export_dir = tmp_path / "06_导出"
    export_dir.mkdir()
    report = {
        "task_id": "t1", "status": "completed", "counts": {"formal": 10},
        "chapters": {str(i): {"state": "passed"} for i in range(1, 11)},
        "export": {"formal_complete": False, "labeled_complete": True},
    }
    (export_dir / "BookRun_20261213_t1_最终报告.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8",
    )

    controller = _Controller()
    other_project = tmp_path / "other_project"
    other_project.mkdir()
    controller.task_planner = TaskPlanner(
        log_callback=controller._log, model_client=controller, project_dir=str(other_project),
    )
    result = _recover_task_from_outline_plan_hit(
        controller, str(tmp_path), str(plan_path), str(tmp_path / "01_大纲" / "x.json"),
    )

    assert result is not None
    assert result["task_plan"]["status"] == "partial"
    assert result["task_plan"]["book_run_status_projection"]["persisted"] is True
    saved = json.loads(plan_path.read_text(encoding="utf-8"))
    assert saved["status"] == "partial"
    projection = saved["book_run_status_projection"]
    assert projection["formal_complete"] is False
    assert projection["word_target_met"] is False
    assert projection["should_persist"] is True
    assert projection["persisted"] is True


def test_recovery_does_not_write_when_status_is_unchanged(tmp_path: Path, monkeypatch):
    import core.book_run_task_status as status_module

    plan_path = tmp_path / "task_plan.json"
    plan_path.write_text(json.dumps({"task_id": "t1", "status": "partial"}), encoding="utf-8")
    monkeypatch.setattr(status_module, "load_latest_book_run_report", lambda *_args: {})

    controller = _Controller()
    result = _recover_task_from_outline_plan_hit(
        controller, str(tmp_path), str(plan_path), "outline.json",
    )

    assert result["task_plan"]["status"] == "partial"
    assert controller.task_planner.calls == []
