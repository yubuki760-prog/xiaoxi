"""accepted 进度摘要的来源状态与前情消费不得把正文节选当事实。"""
from __future__ import annotations

import hashlib
import json

from core.chapter_prompt_summary import format_context_summary


def test_excerpt_summary_is_excluded_from_previous_facts():
    context = {"previous_summaries": [{
        "chapter": 1,
        "summary": "窗外的雨声覆盖了工作室。" * 10,
        "summary_status": "content_excerpt_pending_rebuild",
    }]}
    text = format_context_summary(context, 2)
    assert "窗外的雨声覆盖了" not in text
    assert "摘要待重建" in text


def test_empty_completed_summary_still_counts_and_is_not_fabricated(tmp_path):
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.enable_integrity_check = False
    tracker.backup_enabled = False
    tracker.health_check_interval = 10
    tracker._lock = __import__("threading").RLock()
    tracker.get_progress = lambda task_id: {
        "task_id": task_id, "chapter_summaries": [], "completed_chapters": 0,
        "failed_chapters": [], "failure_counts": {}, "pending_candidate_summaries": {},
        "status": "in_progress", "learning_log": [],
    }
    saved = {}
    tracker._save_state_version = lambda *args, **kwargs: None
    tracker._save_progress = lambda data: saved.update(data) or True
    tracker._pt_update_project_status = lambda data: None
    tracker._build_rolling_summary = lambda task_id, data: data
    tracker._pt_remove_failed = lambda *args: None
    tracker._pt_verify_chapter_file = lambda *args: None
    tracker._log = lambda *args, **kwargs: None

    assert tracker.update_progress("task", 1, True, chapter_summary="", filepath="")
    rows = saved["chapter_summaries"]
    assert len(rows) == 1
    assert rows[0]["status"] == "completed"
    assert rows[0]["summary"] == ""
    assert rows[0]["summary_status"] == "missing_pending_rebuild"
    assert saved["completed_chapters"] == 1


def test_file_excerpt_is_marked_on_completed_update(tmp_path):
    from core.progress_tracker import ProgressTracker

    body = "沈砚秋拆开芯片并确认内鬼身份。" * 12
    path = tmp_path / "正文.md"
    path.write_text(body, encoding="utf-8")
    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.enable_integrity_check = False
    tracker.backup_enabled = False
    tracker.health_check_interval = 10
    tracker._lock = __import__("threading").RLock()
    tracker.get_progress = lambda task_id: {
        "task_id": task_id, "chapter_summaries": [], "completed_chapters": 0,
        "failed_chapters": [], "failure_counts": {}, "pending_candidate_summaries": {},
        "status": "in_progress", "learning_log": [],
    }
    saved = {}
    tracker._save_state_version = lambda *args, **kwargs: None
    tracker._save_progress = lambda data: saved.update(data) or True
    tracker._pt_update_project_status = lambda data: None
    tracker._build_rolling_summary = lambda task_id, data: data
    tracker._pt_remove_failed = lambda *args: None
    tracker._pt_verify_chapter_file = lambda *args: None
    tracker._log = lambda *args, **kwargs: None

    excerpt = body[:150] + "…"
    assert tracker.update_progress("task", 1, True, chapter_summary=excerpt, filepath=str(path))
    row = saved["chapter_summaries"][0]
    assert row["summary_status"] == "content_excerpt_pending_rebuild"
    assert row["summary_usable_as_current"] is False
