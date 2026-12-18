"""重开/未接受章节不得继续计入进度 completed_chapters。"""
from __future__ import annotations

from core.chapter_state_store import ChapterStateStore
from core.progress_tracker import ProgressTracker
from tests.test_projection_rebuilders import _accepted


def _tracker(tmp_path):
    tracker = object.__new__(ProgressTracker)
    tracker._lock = __import__("threading").RLock()
    tracker.backup_enabled = False
    tracker._log = lambda *args, **kwargs: None
    return tracker


def test_reopened_accepted_summary_is_removed_from_completed_count(tmp_path):
    accepted_hash = _accepted(tmp_path)
    tracker = _tracker(tmp_path)
    progress = {
        "task_id": "task-1", "project_dir": str(tmp_path), "total_chapters": 8,
        "completed_chapters": 1, "status": "in_progress", "failed_chapters": [],
        "chapter_summaries": [{
            "chapter": 1, "status": "completed", "summary": "真实摘要",
            "summary_status": "actual_chapter_summary",
        }],
    }
    store = ChapterStateStore(tmp_path)
    store.reopen_confirmed_quality_acceptance(
        1, content_hash=accepted_hash,
        violations=["quality_confirmed_forbidden_claim"],
    )
    numbers = tracker._pt_completed_numbers("task-1", progress)
    assert numbers == set()
    tracker.get_progress = lambda _task_id: progress
    tracker._load_archived_summaries = lambda _task_id: []
    assert tracker.get_completed_chapters("task-1") == 0
    tracker._pt_recalculate_completed(progress, progress["chapter_summaries"])
    assert progress["completed_chapters"] == 0


def test_reaccepted_chapter_restores_completed_after_reopen(tmp_path):
    accepted_hash = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    content = store.candidate_path(1, accepted_hash).read_text(encoding="utf-8")
    reopened = store.reopen_confirmed_quality_acceptance(
        1, content_hash=accepted_hash,
        violations=["quality_confirmed_forbidden_claim"],
    )
    running = store.start_run(
        1, expected_version=reopened.version, run_id="reaccept",
        fencing_token="reaccept-token", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="reaccept",
        fencing_token="reaccept-token", content=content,
    )
    store.commit_candidate(
        1, expected_version=candidate.version, run_id="reaccept",
        fencing_token="reaccept-token", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    tracker = _tracker(tmp_path)
    tracker._load_archived_summaries = lambda _task_id: []
    tracker._pt_pending_candidate = lambda *_args, **_kwargs: None
    progress = {
        "task_id": "task-1", "project_dir": str(tmp_path),
        "completed_chapters": 0,
        "chapter_summaries": [{
            "chapter": 1, "status": "completed", "summary": "真实摘要",
        }],
    }
    tracker._pt_update_summary(
        progress, 1, "真实摘要", None, progress["chapter_summaries"], 0,
    )
    assert progress["completed_chapters"] == 1


def test_legacy_project_without_state_store_keeps_summary_compatibility(tmp_path):
    tracker = _tracker(tmp_path)
    progress = {"completed_chapters": 1, "chapter_summaries": [{
        "chapter": 1, "status": "completed", "summary": "旧摘要",
    }]}
    numbers = tracker._pt_completed_numbers("task-1", progress)
    assert numbers == {1}
