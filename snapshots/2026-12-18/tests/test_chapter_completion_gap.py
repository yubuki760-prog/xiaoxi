"""普通批次全书完成前的缺口核对与旧稿标签边界。"""
from __future__ import annotations

from core.ai_controller_helpers import AIControllerHelperMixin


class _CompletionHost(AIControllerHelperMixin):
    def __init__(self, tracker=None):
        self.progress_tracker = tracker
        self.status_changes = []
        self.completion_events = 0

    def _log(self, *_args, **_kwargs):
        pass

    def _set_task_status(self, status):
        self.status_changes.append(status)

    def _set_creation_allowed(self, allowed, reason=""):
        self.status_changes.append(("creation_allowed", allowed))

    def _gcb_publish_completed_event(self, *_args):
        self.completion_events += 1


def _accepted_chapter(project, number):
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(project)
    text = f"第{number}章 已通过质量验收的正文，内容完整。"
    legacy = store.initialize_legacy(number, text)
    running = store.start_run(
        number, expected_version=legacy.version, run_id=f"r{number}",
        fencing_token=f"f{number}", lease_seconds=600,
    )
    candidate = store.write_candidate(
        number, expected_version=running.version, run_id=f"r{number}",
        fencing_token=f"f{number}", content=text,
    )
    store.commit_candidate(
        number, expected_version=candidate.version, run_id=f"r{number}",
        fencing_token=f"f{number}", content_hash=candidate.candidate_hash,
        quality_status="passed",
    )


def test_last_batch_success_does_not_hide_missing_earlier_chapters(tmp_path):
    _accepted_chapter(tmp_path, 10)
    host = _CompletionHost()
    plan = {"task_id": "t", "total_chapters": 10, "project_dir": str(tmp_path)}

    response = host._gcb_macro_and_finalize(
        "t", plan, [{"chapter": 10, "success": True, "quality_passed": True, "score": 80}], 10, 10,
    )

    assert response["status"] == "in_progress"
    assert response["missing_chapters"] == list(range(1, 10))
    assert response["next_chapter"] == 1
    assert host.status_changes == []
    assert host.completion_events == 0


def test_middle_gap_blocks_completion_even_when_end_batch_passed(tmp_path):
    for number in (1, 3):
        _accepted_chapter(tmp_path, number)
    host = _CompletionHost()
    plan = {"task_id": "t", "total_chapters": 3, "project_dir": str(tmp_path)}

    response = host._gcb_macro_and_finalize(
        "t", plan, [{"chapter": 3, "success": True, "quality_passed": True, "score": 80}], 3, 3,
    )

    assert response["status"] == "in_progress"
    assert response["missing_chapters"] == [2]
    assert host.status_changes == []
    assert host.completion_events == 0


def test_all_accepted_chapters_allow_completion(tmp_path):
    for number in (1, 2):
        _accepted_chapter(tmp_path, number)
    host = _CompletionHost()
    plan = {"task_id": "t", "total_chapters": 2, "project_dir": str(tmp_path)}

    response = host._gcb_macro_and_finalize(
        "t", plan, [{"chapter": 2, "success": True, "quality_passed": True, "score": 80}], 2, 2,
    )

    assert response["status"] == "completed"
    assert host.status_changes == ["completed", ("creation_allowed", False)]
    assert host.completion_events == 1


def test_explicitly_recorded_legacy_text_can_complete_with_label(tmp_path):
    from core.chapter_state_store import ChapterStateStore

    ChapterStateStore(tmp_path).initialize_legacy(1, "旧稿正文虽然未经新质量复评，但真实存在。")

    class Tracker:
        def get_chapter_summaries(self, *_args, **_kwargs):
            return []

        def get_completed_chapter_numbers(self, *_args, **_kwargs):
            return {1}

    host = _CompletionHost(tracker=Tracker())
    plan = {"task_id": "t", "total_chapters": 1, "project_dir": str(tmp_path)}

    response = host._gcb_macro_and_finalize(
        "t", plan, [{"chapter": 1, "success": True, "quality_passed": True, "score": 80}], 1, 1,
    )

    assert response["status"] == "completed"
    assert host.completion_events == 1


def test_unrecorded_legacy_file_is_not_adopted_as_complete(tmp_path):
    from core.chapter_state_store import ChapterStateStore

    ChapterStateStore(tmp_path).initialize_legacy(1, "没有进度完成记录的旧稿不能自动补齐全书。")
    host = _CompletionHost()
    plan = {"task_id": "t", "total_chapters": 1, "project_dir": str(tmp_path)}

    response = host._gcb_macro_and_finalize(
        "t", plan, [{"chapter": 1, "success": True, "quality_passed": True, "score": 80}], 1, 1,
    )

    assert response["status"] == "in_progress"
    assert response["missing_chapters"] == [1]
    assert host.completion_events == 0


def test_task_executor_does_not_complete_on_progress_only_claim(tmp_path):
    from core.chapter_state_store import ChapterStateStore
    from core.task_executor import TaskExecutor

    store = ChapterStateStore(tmp_path)
    state = store.initialize_legacy(1, "曾经完成但现在需要复评的正文。")
    state.transition_quality("needs_review")
    store._save_next_version(state)

    from core.progress_tracker import ProgressTracker

    paused = []
    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.get_progress = lambda _task_id: {
        "failed_chapters": [],
        "chapter_summaries": [{"chapter": 1, "status": "completed"}],
    }
    tracker._load_archived_summaries = lambda _task_id: []
    tracker.pause_task = lambda task_id: paused.append(task_id)
    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = tracker
    executor._log = lambda *_args, **_kwargs: None
    plan = {"task_id": "task-executor-gap", "total_chapters": 1, "project_dir": str(tmp_path)}

    response = executor._executor_batch_outcome(
        plan, 1, 1, [{"chapter": 1, "success": True, "quality_passed": True}],
    )

    assert response["status"] == "needs_review"
    assert response["next_chapter"] == 1
    assert paused == []


def test_task_executor_accepts_valid_accepted_chapter(tmp_path):
    _accepted_chapter(tmp_path, 1)
    from core.progress_tracker import ProgressTracker
    from core.task_executor import TaskExecutor

    paused = []
    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.get_progress = lambda _task_id: {
        "failed_chapters": [],
        "chapter_summaries": [{"chapter": 1, "status": "completed"}],
    }
    tracker._load_archived_summaries = lambda _task_id: []
    tracker.pause_task = lambda task_id: paused.append(task_id)
    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = tracker
    executor._log = lambda *_args, **_kwargs: None
    plan = {"task_id": "task-executor-valid", "total_chapters": 1, "project_dir": str(tmp_path)}

    response = executor._executor_batch_outcome(
        plan, 1, 1, [{"chapter": 1, "success": True, "quality_passed": True}],
    )

    assert response["status"] == "completed"
    assert paused == ["task-executor-valid"]


def test_missing_project_dir_cannot_be_treated_as_no_gap():
    host = _CompletionHost()
    plan = {"task_id": "t", "total_chapters": 10, "project_dir": ""}

    response = host._gcb_macro_and_finalize(
        "t", plan, [{"chapter": 10, "success": True, "quality_passed": True, "score": 80}], 10, 10,
    )

    assert response["status"] == "in_progress"
    assert response["missing_chapters"] == list(range(1, 11))
    assert host.status_changes == []
    assert host.completion_events == 0
