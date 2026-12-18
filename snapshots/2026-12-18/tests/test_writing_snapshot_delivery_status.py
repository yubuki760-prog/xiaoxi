"""BookRun 交付状态只在写作中心快照派生，不回写或谎报 task_plan。"""
from __future__ import annotations

from core.gui_writing_center_mount import (
    _display_project,
    _project_state,
    project_snapshot,
)
from core.gui_writing_presentation import progress_text, technical_details


def _project() -> dict:
    return {
        "project_id": "p1",
        "chapters_written": 20,
        "chapters_total": 20,
        "task_status": "outline_generated",
    }


def test_terminal_book_run_delivery_overrides_stale_outline_status():
    project = _project()
    secondary = {"status": "completed", "delivery_status": "complete_with_secondary"}
    labeled = {"status": "completed", "delivery_status": "complete_with_labels"}
    formal = {"status": "completed", "delivery_status": "formal_complete"}

    assert _project_state(project, secondary) == "partial"
    assert _project_state(project, labeled) == "partial"
    assert _project_state(project, formal) == "completed"


def test_progress_names_delivery_without_mutating_source_plan():
    raw = _project()
    run = {
        "run_id": "run-1", "status": "completed",
        "delivery_status": "complete_with_secondary",
    }
    project = _display_project(raw, run)

    assert raw["task_status"] == "outline_generated"
    assert project["task_status"] == "delivery_review"
    assert project["plan_task_status"] == "outline_generated"
    assert "交付 含次级稿，非正式完整" in progress_text(project)
    details = technical_details(project, run)
    assert "outline_generated" in details
    assert "complete_with_secondary" in details


def test_project_snapshot_uses_descriptor_delivery_without_live_run():
    project = {
        **_project(),
        "plan_task_status": "outline_generated",
        "display_task_status": "delivery_review",
        "delivery_status": "complete_with_secondary",
    }

    assert _project_state(project, None) == "partial"
    assert "含次级稿" in progress_text(project)


def test_project_snapshot_wires_latest_run_into_display_only(monkeypatch):
    run = {"run_id": "run-1", "status": "completed", "delivery_status": "complete_with_labels"}

    class Controller:
        def get_current_writing_context(self):
            return {"project": _project(), "run_id": "run-1"}

        def get_active_book_run(self, run_id=""):
            assert run_id == "run-1"
            return run

    snapshot = project_snapshot(Controller())

    assert snapshot["state"] == "partial"
    assert snapshot["run"] is run
    assert snapshot["project"]["delivery_status"] == "complete_with_labels"
    assert snapshot["project"]["plan_task_status"] == "outline_generated"
