"""全书终审失败不得阻断收尾，手动终审须刷新旧报告新鲜度。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin
from core.ai_controller_helpers import AIControllerHelperMixin


def test_manual_full_audit_refreshes_legacy_report_freshness(monkeypatch, tmp_path):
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
    result = cast(Any, AIChapterActionHandlerMixin)._handle_full_book_audit(ctrl)
    assert refresh_calls == [str(tmp_path)]
    assert result["audit_freshness"]["status"] == "stale"
    assert "旧终审" in result["explanation"]


def test_audit_failure_does_not_block_completion_or_rewrite(monkeypatch, tmp_path):
    def broken_audit(*args, **kwargs):
        message = "audit unavailable"
        raise RuntimeError(message)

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
    cast(Any, AIControllerHelperMixin)._bf_book_completed(ctrl, "t", 47, 47, 90, plan)
    assert paused == []
    assert not plan.get("_final_audit_done")
