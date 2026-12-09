"""Task14：controller 全书完成收尾恰好审计一次，异常可见且不回改正文。"""

from __future__ import annotations

from types import SimpleNamespace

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
    AIControllerHelperMixin._bf_book_completed(ctrl, "t", 30, 30, 90, plan)
    AIControllerHelperMixin._bf_book_completed(ctrl, "t", 30, 30, 90, plan)
    assert calls == [str(tmp_path)]
    assert plan["_final_audit_done"] is True


def test_full_book_commands_route_to_new_services(monkeypatch):
    from core.ai_controller import AIController

    ctrl = object.__new__(AIController)
    ctrl._handle_full_book_audit = lambda: {"action": "full_book_audited"}
    ctrl._handle_full_book_export = lambda prompt="": {"action": "book_exported"}
    assert ctrl._handle_chapter_evaluation("执行全书终审")["action"] == "full_book_audited"
    assert ctrl._handle_chapter_evaluation("导出全书合订")["action"] == "book_exported"


def test_manual_full_audit_refreshes_legacy_report_freshness(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin

    refresh_calls = []
    monkeypatch.setattr("core.book_final_audit.run_project_audit", lambda *_a, **_k: SimpleNamespace(
        status="partial", checked=False, checks={}, as_dict=lambda: {"status": "partial"},
    ))
    monkeypatch.setattr("core.book_final_audit.save_audit_reports", lambda *_a, **_k: {"json": "new.json"})

    def fake_refresh(project_dir):
        refresh_calls.append(project_dir)
        return {"status": "stale", "marker_path": str(tmp_path / "freshness.json")}

    monkeypatch.setattr("core.audit_freshness.refresh_audit_freshness", fake_refresh)
    ctrl = SimpleNamespace(_current_book_project_dir=lambda: str(tmp_path), _log=lambda *_a, **_k: None)
    result = AIChapterActionHandlerMixin._handle_full_book_audit(ctrl)
    assert refresh_calls == [str(tmp_path)]
    assert result["audit_freshness"]["status"] == "stale"
    assert "旧终审" in result["explanation"]


def test_audit_failure_does_not_block_completion_or_rewrite(monkeypatch, tmp_path):
    def broken_audit(*args, **kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr("core.book_final_audit.run_project_audit", broken_audit)
    paused = []
    ctrl = SimpleNamespace(
        _set_task_status=lambda *args: None,
        _set_creation_allowed=lambda *args: None,
        progress_tracker=SimpleNamespace(pause_task=lambda task_id: paused.append(task_id)),
        _bf_word_count_reconciliation=lambda *args: None,
    )
    ctrl._bf_run_final_audit_once = AIControllerHelperMixin._bf_run_final_audit_once.__get__(ctrl)
    plan = {"task_id": "t", "project_dir": str(tmp_path)}
    AIControllerHelperMixin._bf_book_completed(ctrl, "t", 47, 47, 90, plan)
    assert paused == ["t"]
    assert not plan.get("_final_audit_done")
