"""Task6：TaskExecutor 与 helper 共用质量处置，低质/失败不得全书 completed。"""

from __future__ import annotations

import threading
from types import SimpleNamespace

from core.task_executor import TaskExecutor


class Generator:
    def __init__(self):
        self.calls = []

    def generate_chapter(self, **kwargs):
        self.calls.append(kwargs)
        return {"success": True, "content": "正文", "score": 99, "filepath": "unused"}


class Inspector:
    def __init__(self, inspection):
        self.inspection = inspection
        self.calls = 0

    def inspect_chapter(self, **kwargs):
        self.calls += 1
        return dict(self.inspection)


def make_executor(inspection):
    executor = TaskExecutor()
    executor.chapter_generator = Generator()
    executor.quality_inspector = Inspector(inspection)
    executor.progress_tracker = SimpleNamespace(
        update_progress=lambda **kwargs: None, pause_task=lambda task_id: None,
    )
    executor.error_handler = SimpleNamespace(record_error=lambda **kwargs: "err")
    executor._ensure_quality_rules = lambda plan: None
    executor._extract_and_update_lore = lambda *args: None
    executor._log = lambda *args, **kwargs: None
    return executor


def test_executor_l0_high_score_not_completed_and_not_lore_feedback():
    executor = make_executor({
        "score": 99, "passed": True, "issues": [],
        "l0_violations": ["l0_continuity_hard_error"],
    })
    lore_calls = []
    executor._extract_and_update_lore = lambda *args: lore_calls.append(args)
    plan = {"task_id": "t", "total_chapters": 1, "genre": "", "quality_rules": {}}
    result = executor._generate_chapters_batch(plan, 1, 1)
    assert result["status"] != "completed"
    assert result["results"][0]["quality_passed"] is False
    assert result["results"][0]["quality_status"] == "failed"
    assert lore_calls == []
    assert len(executor.chapter_generator.calls) >= 2


def test_executor_l1_near_band_does_not_rewrite():
    executor = make_executor({
        "score": 65, "passed": False, "issues": ["伏笔超期"],
        "l0_violations": [], "l1_signals": ["foreshadow_overdue"],
    })
    plan = {"task_id": "t", "total_chapters": 1, "genre": "", "quality_rules": {}}
    result = executor._generate_chapters_batch(plan, 1, 1)
    assert len(executor.chapter_generator.calls) == 1
    assert result["results"][0]["quality_passed"] is True
    assert result["results"][0]["quality_status"] == "tolerated"


def test_executor_cas_failure_marks_row_unsuccessful_and_skips_lore(tmp_path, monkeypatch):
    executor = make_executor({"score": 80, "passed": True, "l0_violations": []})
    monkeypatch.setattr(
        executor, "_executor_commit_chapter",
        lambda *args: "effect_conflict",
    )
    lore_calls = []
    executor._extract_and_update_lore = lambda *args: lore_calls.append(args)
    plan = {
        "task_id": "t", "total_chapters": 1, "genre": "",
        "quality_rules": {}, "project_dir": str(tmp_path),
    }
    result = executor._generate_chapters_batch(plan, 1, 1)
    row = result["results"][0]
    assert row["success"] is False
    assert row["quality_passed"] is False
    assert row["error_type"] == "effect_conflict"
    assert result["status"] == "needs_review"
    assert lore_calls == []


def test_executor_generation_failure_not_completed_even_at_last_chapter():
    executor = make_executor({"score": 80, "passed": True, "l0_violations": []})
    executor.chapter_generator.generate_chapter = lambda **kwargs: {"success": False, "error": "boom"}
    plan = {"task_id": "t", "total_chapters": 1, "genre": "", "quality_rules": {}}
    result = executor._generate_chapters_batch(plan, 1, 1)
    assert result["status"] != "completed"
    assert result["results"][0]["success"] is False


def test_failed_progress_revokes_only_pregenerated_summary():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._lock = threading.RLock()
    tracker.backup_enabled = False
    tracker.enable_integrity_check = False
    tracker.health_check_interval = 10_000
    tracker._log = lambda *args, **kwargs: None
    data = {
        "task_id": "t", "total_chapters": 2, "completed_chapters": 1,
        "current_chapter": 1, "failed_chapters": [],
        "chapter_summaries": [
            {"chapter": 1, "summary": "已完成", "status": "completed"},
            {"chapter": 2, "summary": "候选预记", "status": "generated_candidate"},
        ],
        "split_chapters": {}, "learning_log": [], "health_check": {},
        "status": "in_progress",
    }
    tracker.get_progress = lambda task_id: data
    tracker._save_progress = lambda progress: True
    tracker._save_state_version = lambda *args: None
    tracker.update_progress(task_id="t", chapter_num=2, success=False, error="quality_not_accepted")
    assert data["completed_chapters"] == 1
    assert [row["chapter"] for row in data["chapter_summaries"]] == [1]
    assert data["status"] != "completed"
    assert data["failed_chapters"] == [2]


def test_failed_rewrite_preserves_previous_accepted_chapter_and_does_not_mark_failed():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._lock = threading.RLock()
    tracker.backup_enabled = False
    tracker.enable_integrity_check = False
    tracker.health_check_interval = 10_000
    tracker._log = lambda *args, **kwargs: None
    data = {
        "task_id": "t", "total_chapters": 1, "completed_chapters": 1,
        "current_chapter": 1, "failed_chapters": [],
        "chapter_summaries": [{"chapter": 1, "summary": "旧完成", "status": "completed"}],
        "split_chapters": {}, "learning_log": [], "health_check": {},
        "status": "completed", "completed_at": "old",
    }
    tracker.get_progress = lambda task_id: data
    tracker._save_progress = lambda progress: True
    tracker._save_state_version = lambda *args: None
    tracker.update_progress(task_id="t", chapter_num=1, success=False, error="rewrite_rejected")
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["status"] == "completed"
    assert data["status"] == "completed"
    assert data["failed_chapters"] == []


def test_executor_rejects_fake_completed_count_without_chapter_summaries():
    from core.task_executor import TaskExecutor

    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = SimpleNamespace(get_progress=lambda task_id: {
        "completed_chapters": 2,
        "failed_chapters": [],
        "chapter_summaries": [
            {"chapter": 1, "status": "completed", "summary": "第一章"},
            {"chapter": 2, "status": "generated_candidate", "summary": "候选"},
        ],
    })
    assert executor._executor_outstanding_chapters("t", 2) == [2]


def test_executor_accepts_complete_formal_summary_set_and_ignores_stale_extra_count():
    from core.task_executor import TaskExecutor

    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = SimpleNamespace(get_progress=lambda task_id: {
        "completed_chapters": 99,
        "failed_chapters": [],
        "chapter_summaries": [
            {"chapter": 1, "status": "completed"},
            {"chapter": 2, "status": "approved"},
        ],
    })
    assert executor._executor_outstanding_chapters("t", 2) == []


def test_executor_keeps_legacy_counter_fallback_when_summaries_are_unavailable():
    from core.task_executor import TaskExecutor

    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = SimpleNamespace(
        get_progress=lambda task_id: {"completed_chapters": 1, "failed_chapters": []},
    )
    assert executor._executor_outstanding_chapters("t", 2) == [2]


def test_executor_uses_archived_formal_chapter_numbers_for_long_book():
    from core.task_executor import TaskExecutor

    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = SimpleNamespace(
        get_progress=lambda task_id: {"completed_chapters": 60, "failed_chapters": []},
        get_completed_chapter_numbers=lambda task_id: set(range(1, 61)),
    )
    assert executor._executor_outstanding_chapters("t", 60) == []


def test_executor_batch_outcome_passes_project_dir_to_completed_numbers():
    from core.task_executor import TaskExecutor

    seen = []

    def completed_numbers(task_id, project_dir=""):
        seen.append(project_dir)
        return {1}

    executor = TaskExecutor.__new__(TaskExecutor)
    executor.progress_tracker = SimpleNamespace(
        get_progress=lambda task_id: {"failed_chapters": []},
        get_completed_chapter_numbers=completed_numbers,
        pause_task=lambda task_id: None,
    )
    executor._log = lambda *args, **kwargs: None
    outcome = executor._executor_batch_outcome(
        {"task_id": "t", "total_chapters": 1, "project_dir": "/tmp/project-a"},
        1, 1, [{"quality_passed": True}],
    )
    assert outcome["status"] == "completed"
    assert seen == ["/tmp/project-a"]


def test_final_audit_helper_passes_project_dir_to_completed_numbers(monkeypatch):
    import core.chapter_completion_evidence as evidence
    from core.ai_controller_helpers import _bf_missing_completed_chapters

    monkeypatch.setattr(
        evidence, "missing_accepted_chapters",
        lambda project_dir, total, completed: [],
    )
    seen = []

    def completed_numbers(task_id, project_dir=""):
        seen.append(project_dir)
        return {1}

    tracker = SimpleNamespace(
        get_chapter_summaries=lambda task_id: [],
        get_completed_chapter_numbers=completed_numbers,
    )
    ctrl = SimpleNamespace(progress_tracker=tracker)
    missing = _bf_missing_completed_chapters(
        ctrl, "t", {"project_dir": "/tmp/project-a"}, 1,
    )
    assert missing == []
    assert seen == ["/tmp/project-a"]


def test_completed_numbers_uses_explicit_dir_when_progress_record_lacks_it():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.get_progress = lambda task_id: {"chapter_summaries": []}
    tracker._load_archived_summaries = lambda task_id: [{"chapters": "1-50"}]
    seen = []

    def recover(progress, archived, project_dir=""):
        seen.append(project_dir)
        return {1}

    tracker._pt_legacy_archive_chapter_states = recover
    tracker._pt_filter_current_chapter_states = lambda numbers, progress, project_dir: numbers
    numbers = tracker.get_completed_chapter_numbers(
        "t", project_dir="/tmp/project-a",
    )
    assert numbers == {1}
    assert seen == ["/tmp/project-a"]


def test_progress_completed_numbers_include_only_new_archive_formal_events():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.get_progress = lambda task_id: {"chapter_summaries": [
        {"chapter": 60, "status": "completed"},
    ]}
    tracker._load_archived_summaries = lambda task_id: [
        {"key_events": [1, 2], "formal_chapters": [1]},
        {"key_events": [3], "formal_chapters": [3]},
    ]
    assert tracker.get_completed_chapter_numbers("t") == {1, 3, 60}


def test_new_progress_record_persists_project_dir_for_legacy_archive_recovery():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.health_check_interval = 10
    tracker.silent_health_check = True
    saved = {}
    tracker._save_progress = lambda data: saved.update(data) or True
    tracker._log = lambda *args, **kwargs: None

    record = tracker.create_progress_record({
        "task_id": "t", "project_dir": "/tmp/project-a", "total_chapters": 60,
    })

    assert record["project_dir"] == "/tmp/project-a"
    assert saved["project_dir"] == "/tmp/project-a"


def test_legacy_archive_without_formal_numbers_uses_accepted_chapter_state(tmp_path):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.progress_tracker import ProgressTracker
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    ChapterStateStore(tmp_path).migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "旧正式稿", passed=True,
        quality_status="passed", operation_id="legacy-archive-1",
        explicit_rewrite=True,
    )
    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._load_archived_summaries = lambda task_id: [{"chapters": "1-50", "key_events": [1]}]
    progress = {"task_id": "t", "project_dir": "", "chapter_summaries": []}
    tracker.get_progress = lambda task_id: progress

    assert tracker.get_completed_chapter_numbers(
        "t", project_dir=str(tmp_path),
    ) == {1}


def test_legacy_archive_candidate_or_missing_body_is_not_completed(tmp_path):
    from core.chapter_state_store import ChapterStateStore
    from core.progress_tracker import ProgressTracker
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.initialize_legacy(1, content="未放行稿")
    state = store.load(1)
    running = store.start_run(
        1, expected_version=state.version, run_id="candidate-run",
        fencing_token="candidate-token", lease_seconds=600,
    )
    store.write_candidate(
        1, expected_version=running.version, run_id="candidate-run",
        fencing_token="candidate-token", content="未放行候选稿",
    )
    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._load_archived_summaries = lambda task_id: [{"chapters": "1-50", "key_events": [1]}]
    progress = {"task_id": "t", "project_dir": str(tmp_path), "chapter_summaries": []}

    assert tracker._pt_completed_numbers("t", progress) == set()


def test_candidate_update_with_stale_count_cannot_mark_book_completed():
    tracker, data = _rewrite_tracker_for_status()
    data.update({
        "total_chapters": 2, "completed_chapters": 2, "status": "in_progress",
        "chapter_summaries": [{"chapter": 1, "status": "completed"}],
    })
    tracker.update_progress(task_id="t", chapter_num=2, success=None, chapter_summary="候选")
    assert data["status"] != "completed"


def _rewrite_tracker_for_status():
    import threading

    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._lock = threading.RLock()
    tracker.backup_enabled = False
    tracker.enable_integrity_check = False
    tracker.health_check_interval = 10_000
    tracker._log = lambda *args, **kwargs: None
    tracker._save_state_version = lambda *args: None
    tracker._save_progress = lambda progress: True
    tracker._save_project_experience = lambda progress: None
    tracker._trim_learning_log = lambda progress: None
    tracker._load_archived_summaries = lambda task_id: []
    data = {
        "task_id": "t", "total_chapters": 1, "completed_chapters": 0,
        "current_chapter": 1, "failed_chapters": [], "chapter_summaries": [],
        "split_chapters": {}, "learning_log": [], "health_check": {},
        "status": "in_progress",
    }
    tracker.get_progress = lambda task_id: data
    return tracker, data


def test_first_time_failure_with_stale_full_count_revokes_fake_completion():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._lock = threading.RLock()
    tracker.backup_enabled = False
    tracker.enable_integrity_check = False
    tracker.health_check_interval = 10_000
    tracker._log = lambda *args, **kwargs: None
    data = {
        "task_id": "t", "total_chapters": 1, "completed_chapters": 1,
        "current_chapter": 1, "failed_chapters": [], "chapter_summaries": [],
        "split_chapters": {}, "learning_log": [], "health_check": {},
        "status": "completed", "completed_at": "old",
    }
    tracker.get_progress = lambda task_id: data
    tracker._save_progress = lambda progress: True
    tracker._save_state_version = lambda *args: None
    tracker.update_progress(task_id="t", chapter_num=1, success=False, error="quality_not_accepted")
    assert data["completed_chapters"] == 0
    assert data["status"] != "completed"
    assert data["failed_chapters"] == [1]


def test_accepted_update_converts_candidate_without_double_count():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._lock = threading.RLock()
    tracker.backup_enabled = False
    tracker.enable_integrity_check = False
    tracker.health_check_interval = 10_000
    tracker._log = lambda *args, **kwargs: None
    summary = {"chapter": 1, "summary": "候选", "status": "generated_candidate"}
    data = {
        "task_id": "t", "total_chapters": 1, "completed_chapters": 0,
        "current_chapter": 0, "failed_chapters": [], "chapter_summaries": [summary],
        "split_chapters": {}, "learning_log": [], "health_check": {}, "status": "in_progress",
    }
    tracker.get_progress = lambda task_id: data
    tracker._save_progress = lambda progress: True
    tracker._save_state_version = lambda *args: None
    tracker.update_progress(task_id="t", chapter_num=1, success=True, chapter_summary="正式")
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["status"] == "completed"
    assert data["status"] == "completed"


def test_progress_tracker_persists_quality_fields(tmp_path):
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker._lock = threading.RLock()
    tracker.backup_enabled = False
    tracker.enable_integrity_check = False
    tracker.health_check_interval = 10_000
    tracker._log = lambda *args, **kwargs: None
    summary = {"chapter": 1, "summary": "旧摘要", "status": "completed"}
    data = {
        "task_id": "t", "total_chapters": 1, "completed_chapters": 1,
        "current_chapter": 1, "failed_chapters": [], "chapter_summaries": [summary],
        "split_chapters": {}, "learning_log": [], "last_error": None,
        "health_check": {},
    }
    saved = []
    tracker.get_progress = lambda task_id: data
    tracker._save_progress = lambda progress: saved.append(progress)
    tracker._save_state_version = lambda *args: None

    assert tracker.update_progress(
        task_id="t", chapter_num=1, success=True,
        chapter_summary="新摘要", quality_score=65, quality_status="tolerated",
    )
    assert saved[-1]["chapter_summaries"][0]["quality_score"] == 65
    assert saved[-1]["chapter_summaries"][0]["quality_status"] == "tolerated"
