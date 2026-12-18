"""Historical workpackage export selection regressions; moved unchanged."""
from __future__ import annotations

from core.book_run import BookRunStore
from tests.test_writing_controller_adapter import _host


def test_workpackage_without_run_uses_latest_historical_run_not_active_only(tmp_path):
    host, paths = _host(tmp_path)
    store = BookRunStore(paths[0])
    first = store.create(
        task_id="task-1", start_chapter=1, end_chapter=1,
        total_chapters=3, run_id="run-history-old",
    )
    store.update(
        first["run_id"], expected_version=first["version"],
        mutator=lambda run: run.update({"status": "blocked", "updated_at": "2026-12-15T20:00:00+08:00"}),
    )
    latest = store.create(
        task_id="task-1", start_chapter=1, end_chapter=3,
        total_chapters=3, run_id="run-history-latest",
    )
    store.update(
        latest["run_id"], expected_version=latest["version"],
        mutator=lambda run: run.update({"status": "completed", "updated_at": "2026-12-15T23:00:00+08:00"}),
    )
    reports = paths[0] / "system" / "book_runs" / "reports"
    reports.mkdir(parents=True)
    report = reports / "run-history-latest_summary.md"
    report.write_text("# 工作包\n", encoding="utf-8")

    result = host._export_workpackage("")

    assert result["status"] == "accepted"
    assert result["run_id"] == "run-history-latest"
    assert result["files"] == [str(paths[0] / "06_导出" / "工作包" / "run-history-latest" / report.name)]
    assert not host.current_book_run_id


def test_workpackage_explicit_historical_run_is_not_replaced_by_latest(tmp_path):
    host, paths = _host(tmp_path)
    store = BookRunStore(paths[0])
    for run_id, status in (("run-explicit-blocked", "blocked"), ("run-explicit-done", "completed")):
        run = store.create(
            task_id="task-1", start_chapter=1, end_chapter=1,
            total_chapters=3, run_id=run_id,
        )
        store.update(run_id, expected_version=run["version"], mutator=lambda item: item.update({"status": status}))

    result = host._export_workpackage("run-explicit-blocked")

    assert result["status"] == "accepted"
    assert result["run_id"] == "run-explicit-blocked"


def test_workpackage_without_any_run_returns_actionable_not_found(tmp_path):
    host, _ = _host(tmp_path)

    result = host._export_workpackage("")

    assert result["status"] == "run_not_found"
    assert result["code"] == "no_task_book_run"
    assert "全书导出" in result["message"]
