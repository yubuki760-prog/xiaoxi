"""Task14：controller 全书完成收尾恰好审计一次，异常可见且不回改正文。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin
from core.ai_controller_helpers import AIControllerHelperMixin


def test_book_completed_runs_project_audit_once(monkeypatch, tmp_path):
    calls = []

    class Result:
        status = "partial"

    def fake_audit(project_dir, max_llm_calls=0):
        calls.append(project_dir)
        return Result()

    monkeypatch.setattr("core.book_final_audit.run_project_audit", fake_audit)
    monkeypatch.setattr("core.book_final_audit.save_audit_reports", lambda *args: {})
    ctrl = SimpleNamespace(
        _set_task_status=lambda *args: None,
        _set_creation_allowed=lambda *args: None,
        progress_tracker=SimpleNamespace(pause_task=lambda *args: None),
        _bf_word_count_reconciliation=lambda *args: None,
    )
    ctrl._bf_run_final_audit_once = AIControllerHelperMixin._bf_run_final_audit_once.__get__(ctrl)
    plan = {"task_id": "t", "project_dir": str(tmp_path)}
    helper = cast(Any, AIControllerHelperMixin)
    helper._bf_book_completed(ctrl, "t", 30, 30, 90, plan)
    helper._bf_book_completed(ctrl, "t", 30, 30, 90, plan)
    assert calls == [str(tmp_path)]
    assert plan["_final_audit_done"] is True


def test_book_completed_finalizes_progress_without_pausing():
    progress = {
        "task_id": "t", "total_chapters": None, "completed_chapters": 3,
        "chapter_summaries": [{"chapter": n, "status": "completed"} for n in (1, 2, 3)],
        "failed_chapters": [], "status": "in_progress", "learning_log": [],
    }
    paused = []
    saved = []

    class Tracker:
        def get_progress(self, task_id):
            assert task_id == "t"
            return progress

        def _pt_update_project_status(self, data):
            assert data["total_chapters"] == 3
            data["status"] = "completed"

        def _save_progress(self, data):
            saved.append(data)

        def pause_task(self, task_id):
            paused.append(task_id)

    ctrl = SimpleNamespace(
        _set_task_status=lambda *args: None,
        _set_creation_allowed=lambda *args: None,
        progress_tracker=Tracker(),
    )
    cast(Any, AIControllerHelperMixin)._bf_book_completed(
        ctrl, "t", 3, 3, 75, {"total_chapters": 3},
    )
    assert paused == []
    assert progress["status"] == "completed"
    assert saved == [progress]

    legacy_ctrl = SimpleNamespace(
        _set_task_status=lambda *args: None,
        _set_creation_allowed=lambda *args: None,
        progress_tracker=Tracker(),
        _format_macro_score=lambda value: str(value),
        _gcb_publish_completed_event=lambda *args: None,
    )
    cast(Any, AIControllerHelperMixin)._gcb_completion_finalize(
        legacy_ctrl, "t", {"total_chapters": 3}, 3, 3, 75, "",
    )
    assert paused == []
    assert progress["status"] == "completed"
    assert len(saved) == 2


def test_book_run_formal_complete_passes_task_id_and_plan(monkeypatch, tmp_path):
    import core.book_run as book_run
    import core.book_run_adapter as book_run_adapter

    captured = []

    class Store:
        def __init__(self, project_dir):
            pass

        def get(self, run_id):
            return None

        def create(self, **kwargs):
            return {"run_id": "run-1", "version": 1}

    class Runner:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, run_id):
            return {
                "status": "completed", "delivery_status": "formal_complete",
                "counts": {"formal": 3}, "chapters": {},
            }

    monkeypatch.setattr(book_run, "BookRunStore", Store)
    monkeypatch.setattr(book_run, "BookRunRunner", Runner)
    monkeypatch.setattr(book_run_adapter, "ActiveChainBookAdapter", lambda *args, **kwargs: object())
    plan = {"task_id": "task-entry", "total_chapters": 3}
    ctrl = SimpleNamespace(
        _gcb_book_run_plan_revision=lambda plan: 1,
        _gcb_completion_finalize=lambda *args: captured.append(args) or {"status": "completed"},
    )
    cast(Any, AIControllerHelperMixin)._gcb_run_book_run(
        ctrl, plan, str(tmp_path), 1, 3, 3,
    )
    assert captured[0][0] == "task-entry"
    assert captured[0][1] is plan


def test_full_book_commands_route_to_new_services(monkeypatch):
    from core.ai_controller import AIController

    ctrl = SimpleNamespace(
        _handle_full_book_audit=lambda: {"action": "full_book_audited"},
        _handle_full_book_export=lambda prompt="": {"action": "book_exported"},
    )
    result = cast(Any, AIController)._handle_chapter_evaluation(ctrl, "执行全书终审")
    assert result["action"] == "full_book_audited"
    result = cast(Any, AIController)._handle_chapter_evaluation(ctrl, "导出全书合订")
    assert result["action"] == "book_exported"
