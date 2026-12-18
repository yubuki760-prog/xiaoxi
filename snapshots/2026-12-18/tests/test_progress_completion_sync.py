"""accepted 恢复记录与全书完成进度同步不得只存在于未接线 helper。"""
from __future__ import annotations

from core.progress_missing_task_recovery import (
    ensure_accepted_progress_record,
    finalize_completed_progress,
)


class _Tracker:
    def __init__(self, progress=None):
        self.progress = progress
        self.status_updates = []
        self.saved = []

    def get_progress(self, task_id):
        return self.progress

    def create_progress_record(self, record):
        self.progress = dict(record)
        return self.progress

    def _pt_update_project_status(self, progress):
        self.status_updates.append(dict(progress))

    def _save_progress(self, progress):
        self.saved.append(dict(progress))


def test_accepted_success_creates_missing_progress_with_provenance():
    tracker = _Tracker()

    result = ensure_accepted_progress_record(tracker, "task-1", True)

    assert result is not None
    assert result["task_id"] == "task-1"
    assert result["status"] == "in_progress"
    assert result["progress_identity_source"] == "accepted_chapter_recovery_unknown_plan"


def test_finalize_completed_progress_backfills_plan_and_saves():
    progress = {"task_id": "task-1", "status": "writing", "total_chapters": None}
    tracker = _Tracker(progress)

    assert finalize_completed_progress(tracker, "task-1", 20) is True
    assert progress["total_chapters"] == 20
    assert len(tracker.status_updates) == 1
    assert len(tracker.saved) == 1
    assert tracker.saved[0]["last_updated"]


def test_finalize_does_not_create_missing_progress():
    tracker = _Tracker(None)

    assert finalize_completed_progress(tracker, "task-1", 20) is False
    assert tracker.status_updates == [] and tracker.saved == []
