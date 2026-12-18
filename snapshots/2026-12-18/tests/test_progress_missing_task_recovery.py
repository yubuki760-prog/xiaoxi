"""真实批量入口绕过 TaskExecutor 时，accepted 进度不能静默丢失。"""
from __future__ import annotations

import threading

from core.progress_tracker import ProgressTracker


def _tracker(tmp_path, monkeypatch):
    import core.progress_tracker as module

    monkeypatch.setattr(module, "TASK_TRACKING_DIR", str(tmp_path / "tracking"))
    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.progress_dir = str(tmp_path / "tracking" / "progress")
    tracker.backup_dir = str(tmp_path / "tracking" / "progress_backups")
    tracker.version_dir = str(tmp_path / "tracking" / "state_versions")
    for directory in (tracker.progress_dir, tracker.backup_dir, tracker.version_dir):
        import os

        os.makedirs(directory, exist_ok=True)
    tracker.disk_cache = None
    tracker.enable_integrity_check = False
    tracker.backup_enabled = False
    tracker.enable_hash_verification = False
    tracker.atomic_operation_enabled = True
    tracker.health_check_interval = 10
    tracker.silent_health_check = True
    tracker.professional_log_enabled = False
    tracker.internal_log_enabled = False
    tracker.max_versions = 2
    tracker._lock = threading.RLock()
    tracker._log = lambda *args, **kwargs: None
    return tracker


def test_accepted_update_creates_missing_recovery_record(tmp_path, monkeypatch):
    tracker = _tracker(tmp_path, monkeypatch)
    assert tracker.get_progress("task-1") is None

    assert tracker.update_progress(
        "task-1", 1, True, chapter_summary="沈砚秋发现存储卡并决定追查。",
        filepath="", quality_score=88, quality_status="passed",
        summary_status="actual_chapter_summary",
    ) is True
    data = tracker.get_progress("task-1")
    assert data["task_id"] == "task-1"
    assert data["total_chapters"] is None
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["summary_status"] == "actual_chapter_summary"


def test_candidate_update_does_not_invent_missing_task(tmp_path, monkeypatch):
    tracker = _tracker(tmp_path, monkeypatch)
    assert tracker.update_progress("task-2", 1, None, chapter_summary="候选") is False
    assert tracker.get_progress("task-2") is None
