from __future__ import annotations

import json
from pathlib import Path

from core.book_run_task_status import project_task_status


def test_outline_only_plan_stays_outline_generated():
    plan = {"status": "outline_generated", "chapters": []}
    result = project_task_status(plan, {"chapters": {}})
    assert result["status"] == "outline_generated"
    assert result["should_persist"] is False


def test_terminal_partial_run_moves_stale_outline_to_partial():
    plan = {"task_id": "t", "status": "outline_generated"}
    report = {
        "status": "completed",
        "delivery_status": "complete_with_secondary",
        "target": {"start": 1, "end": 20},
        "counts": {"formal": 10, "secondary_prose": 10, "failed": 0},
        "export": {"formal_complete": False, "labeled_complete": True},
        "word_reconciliation": {"target_met": False},
    }
    result = project_task_status(plan, report)
    assert result["status"] == "partial"
    assert result["should_persist"] is True
    assert result["run_status"] == "completed"
    assert result["formal_complete"] is False
    assert result["word_target_met"] is False
    assert result["delivery_complete"] is False


def test_formal_complete_and_word_target_maps_to_completed():
    plan = {"status": "in_progress"}
    report = {
        "status": "done",
        "delivery_status": "formal_complete",
        "target": {"start": 1, "end": 20},
        "counts": {"formal": 20},
        "export": {"formal_complete": True, "labeled_complete": True},
        "word_reconciliation": {"target_met": True},
        "projections": {"complete": True},
    }
    result = project_task_status(plan, report)
    assert result["status"] == "completed"
    assert result["formal_complete"] is True
    assert result["delivery_complete"] is True


def test_failed_run_is_failed_not_completed():
    result = project_task_status({"status": "in_progress"}, {"status": "failed"})
    assert result["status"] == "failed"


def test_include_secondary_opt_in_adds_s1_only_to_requested_total(tmp_path):
    from core.book_run_task_status import reconcile_report_words

    (tmp_path / "project_plan.json").write_text(
        '{"total_words": 100}', encoding="utf-8",
    )
    rows = {
        "1": {"state": "passed", "filepath": str(tmp_path / "formal.md")},
        "2": {"state": "secondary_prose", "filepath": str(tmp_path / "s1.md")},
    }
    (tmp_path / "formal.md").write_text("正" * 40, encoding="utf-8")
    (tmp_path / "s1.md").write_text("次" * 60, encoding="utf-8")
    report = {"chapters": rows, "counts": {"formal": 1, "secondary_prose": 1}}

    formal_only = reconcile_report_words(report, tmp_path)
    with_secondary = reconcile_report_words(report, tmp_path, include_secondary=True)

    assert formal_only["actual_words"] == 40
    assert formal_only["secondary_words"] == 60
    assert formal_only["target_met"] is False
    assert with_secondary["actual_words"] == 100
    assert with_secondary["target_met"] is True


def _real_run_plan():
    project = Path("novel_projects/现代高武、校园联赛、功法组合博弈_作品_4ecdb128b07a")
    plan_path = project / "system" / "task_plans" / "task_d04bf9164d2e.json"
    if not plan_path.is_file():
        return None, None, None
    return project, plan_path, json.loads(plan_path.read_text(encoding="utf-8-sig"))


def _assert_real_word_reconciliation(words):
    assert words["expected_words"] == 60000
    assert 25000 < words["actual_words"] < 36000
    assert words["secondary_words"] > 10000
    assert words["minimum_words"] == 54000
    assert words["maximum_words"] == 66000
    assert words["target_met"] is False


def test_real_old_run_report_moves_actual_stale_task_to_partial():
    from core.book_run_task_status import apply_latest_book_run_status

    project, plan_path, plan = _real_run_plan()
    if plan is None:
        return
    updated = apply_latest_book_run_status(plan, project)
    projection = updated["book_run_status_projection"]
    assert updated["status"] == "partial"
    assert projection["formal_complete"] is False
    assert projection["word_target_met"] is False
    assert projection["delivery_complete"] is False
    _assert_real_word_reconciliation(projection["word_reconciliation"])
    # 原文件保持不变，恢复投影不等于隐式改写历史任务。
    saved = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    assert saved["status"] == "outline_generated"


# ---------------------------------------------------------------------------
# GI-20261216-231116：completed 不得无条件粘住，较新不完整报告必须降级并提示复核
# ---------------------------------------------------------------------------
def _incomplete_report(finished_at: str) -> dict:
    return {
        "status": "completed",
        "counts": {"formal": 2, "secondary_prose": 0, "missing_prose": 1},
        "export": {"formal_complete": False, "labeled_complete": False},
        "word_reconciliation": {"target_met": False},
        "projections": {"complete": False},
        "finished_at": finished_at,
    }


def test_completed_plan_downgrades_when_newer_report_incomplete():
    plan = {"task_id": "t", "status": "completed"}
    result = project_task_status(plan, _incomplete_report("2026-12-17T10:00:00"))
    assert result["status"] == "partial"
    assert result["should_persist"] is True
    assert result["delivery_complete"] is False
    assert result["needs_review"] is True
    assert "formal_chapters_incomplete" in result["review_reasons"]
    assert "missing_prose" in result["review_reasons"]


def test_completed_plan_keeps_status_but_flags_older_late_report():
    plan = {
        "task_id": "t",
        "status": "completed",
        "book_run_status_projection": {"report_finished_at": "2026-12-17T12:00:00"},
    }
    result = project_task_status(plan, _incomplete_report("2026-12-16T08:00:00"))
    assert result["status"] == "completed"
    assert result["needs_review"] is True
    assert "stale_report_ignored" in result["review_reasons"]


def test_completed_plan_new_blocked_run_is_marked_paused():
    plan = {"task_id": "t", "status": "completed"}
    report = {"status": "blocked", "counts": {"missing_prose": 1}, "finished_at": "2026-12-17T10:00:00"}
    result = project_task_status(plan, report)
    assert result["status"] == "paused"
    assert result["should_persist"] is True
    assert "run_blocked" in result["review_reasons"]
