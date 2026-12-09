"""复查回归 P0：未放行稿不得经 helper 写正式六件套/进度。"""

from __future__ import annotations

from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin, _record_gcb_chapter_progress


class _Controller:
    def __init__(self):
        self.persisted = []
        self.audit_only = []
        self.progress = []
        self.logs = []
        self.chapter_generator = SimpleNamespace(generate_chapter=lambda **kwargs: {"success": True, "content": "候选", "filepath": "body.md"})
        self.error_handler = SimpleNamespace(record_error=lambda **kwargs: "err")
        self.progress_tracker = SimpleNamespace(update_progress=lambda **kwargs: self.progress.append(kwargs))

    def _gcb_build_outline_context(self, task_id, task_plan):
        return {}

    def _gcb_initial_inspect(self, generation_res, task_plan, chapter, outline_ctx):
        return "正文", {"passed": False, "score": 20, "issues": []}

    def _gcb_rewrite_loop(self, task_id, generation_res, content, inspection, *args, **kwargs):
        generation_res = dict(generation_res)
        generation_res["_quality_attempt_hashes"] = []
        return generation_res, content, inspection

    def _gcb_final_quality(self, inspection, generation_res, task_plan, chapter):
        return False, 20.0, "blocked"

    def _gcb_resolve_proj_dir(self, task_plan, file_path):
        return task_plan["project_dir"]

    def _gcb_record_temp_rule(self, *args, **kwargs):
        return None

    def _gcb_fail_result(self, task_id, chapter, generation_res, error_type, message):
        self.progress.append({"success": False, "error": error_type})
        return {"action": "continue", "result": {"chapter": chapter, "success": False, "error_type": error_type}}

    def _log(self, *args, **kwargs):
        self.logs.append(args)


def test_rejected_quality_skips_six_piece_and_records_failed_progress(tmp_path, monkeypatch):
    ctrl = _Controller()
    ctrl._gcb_persist_six_piece = lambda *args: ctrl.persisted.append(args)

    def audit_spy(ctrl, proj, gen, chap, inspection, passed, score):
        ctrl.audit_only.append((chap, passed))

    monkeypatch.setattr(
        "core.ai_controller_helpers._gcb_persist_quality_audit_only", audit_spy,
    )
    result = AIControllerHelperMixin._gcb_generate_and_inspect(
        ctrl, "t", 1, {"task_id": "t", "project_dir": str(tmp_path)},
    )
    assert result["result"]["success"] is False
    # 拒绝稿允许独立质检审计，但不得走正式六件套/正文投影。
    assert ctrl.persisted == []
    assert ctrl.audit_only == [(1, False)]
    assert ctrl.progress[-1]["success"] is False


def test_existing_legacy_prose_blocks_before_generation(tmp_path):
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    ctrl = _Controller()
    calls = []
    ctrl.chapter_generator.generate_chapter = lambda **kwargs: calls.append(kwargs)
    result = AIControllerHelperMixin._gcb_generate_and_inspect(
        ctrl, "t", 1, {"task_id": "t", "project_dir": str(tmp_path)},
    )
    assert result["result"]["error_type"] == "legacy_requires_explicit_rewrite"
    assert calls == []
    assert store.load(1).source_status == "legacy_unverified"


def test_candidate_progress_does_not_increment_completion():
    calls = []
    tracker = SimpleNamespace(update_progress=lambda **kwargs: calls.append(kwargs))
    ctrl = SimpleNamespace(progress_tracker=tracker)
    _record_gcb_chapter_progress(
        ctrl, "t", 1, "候选正文", "body.md", False, 20.0, "blocked",
        candidate=True,
    )
    assert calls[-1]["success"] is None
    assert calls[-1]["chapter_summary"] == "候选正文"


def test_generator_post_save_uses_candidate_progress_not_completed():
    from core.chapter_generator import ChapterGenerator

    calls = []
    gen = ChapterGenerator.__new__(ChapterGenerator)
    gen.progress_tracker = SimpleNamespace(update_progress=lambda **kwargs: calls.append(kwargs))
    gen.context_builder = None
    gen._log = lambda *args, **kwargs: None
    gen._ghc_pst_record_milestone = lambda *args: (_ for _ in ()).throw(AssertionError("终检前不得记里程碑"))
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write("正文")
        path = f.name
    try:
        gen._ghc_post_save_tracking("t", 1, "正文", {}, {}, {"filepath": path}, False)
    finally:
        import os
        os.unlink(path)
    assert calls[-1]["success"] is None
    assert calls[-1]["chapter_summary"] == "正文"


def test_arc_finalize_requires_worldwide_completion_not_only_results():
    from core.ai_controller_helpers import AIControllerHelperMixin

    class _Finalize(_Controller):
        def _bf_total_chapters(self, plan):
            return 3

        def _bf_macro_score(self, results):
            return 80.0, ""

        def _bf_book_completed(self, *args, **kwargs):
            raise AssertionError("前两章未完成时不得触发全书完成")

    ctrl = _Finalize()
    ctrl.progress_tracker.get_chapter_summaries = lambda task_id: []
    result = AIControllerHelperMixin._batch_finalize(
        ctrl, {"task_id": "t", "total_chapters": 3}, 3, 3,
        [{"chapter": 3, "success": True, "quality_passed": True}],
    )
    assert result["status"] != "completed"
    assert result.get("missing_chapters")


def test_accepted_progress_is_recorded_as_completed():
    calls = []
    tracker = SimpleNamespace(update_progress=lambda **kwargs: calls.append(kwargs))
    ctrl = SimpleNamespace(progress_tracker=tracker)
    _record_gcb_chapter_progress(
        ctrl, "t", 1, "正式正文", "body.md", True, 88.0, "passed",
    )
    assert calls[-1]["success"] is True
    assert calls[-1]["quality_status"] == "passed"


def _seed_accepted_for_context(tmp_path):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="迁移旧稿", task_id="t")
    accepted = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "旧正式稿", passed=True,
        quality_status="passed", explicit_rewrite=True, operation_id="old-accept",
    )
    assert accepted["accepted"] is True
    return layout, store, accepted


def _build_context_ending(tmp_path):
    from core.context_builder import ContextBuilder

    context = {"last_chapter_ending": ""}
    builder = ContextBuilder.__new__(ContextBuilder)
    builder._log = lambda *args, **kwargs: None
    builder._cbc_last_chapter_ending(2, str(tmp_path), context)
    return context["last_chapter_ending"]


def test_rejected_rewrite_restores_old_accepted_body_and_context(tmp_path):
    from pathlib import Path

    from core.chapter_generation_commit import commit_generated_chapter

    layout, store, old = _seed_accepted_for_context(tmp_path)
    from pathlib import Path as _Path

    _Path(layout.chapter_text_path(1)).write_text("被拒绝的新稿", encoding="utf-8")
    rejected = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "被拒绝的新稿", passed=False,
        quality_status="blocked", explicit_rewrite=True,
        operation_id="reject-new", attempt_hashes=[old["content_hash"]],
    )
    assert rejected["accepted"] is False
    body = Path(layout.chapter_text_path(1)).read_text(encoding="utf-8-sig")
    assert body == "旧正式稿"
    ending = _build_context_ending(tmp_path)
    assert "旧正式稿" in ending
    assert "被拒绝的新稿" not in ending
    assert store.load(1).accepted_hash == old["content_hash"]


def test_unaccepted_candidate_body_is_never_used_as_previous_ending(tmp_path):
    from pathlib import Path

    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, task_id="t")
    state = store.load(1)
    store.start_run(
        1, expected_version=state.version, run_id="reject",
        fencing_token="token", lease_seconds=300,
    )
    Path(layout.chapter_text_path(1)).write_text("失败稿", encoding="utf-8")
    assert _build_context_ending(tmp_path) == ""


def test_legacy_body_remains_allowed_as_context(tmp_path):
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="用户旧稿", task_id="t")
    assert store.load(1).source_status == "legacy_unverified"
    assert "用户旧稿" in _build_context_ending(tmp_path)


def test_short_batch_rejection_restores_projection_through_real_helper(tmp_path, monkeypatch):
    from pathlib import Path

    from core.ai_controller_helpers import AIControllerHelperMixin

    layout, store, old = _seed_accepted_for_context(tmp_path)
    Path(layout.chapter_text_path(1)).write_text("入口拒绝新稿", encoding="utf-8")
    ctrl = _Controller()
    ctrl._gcb_initial_inspect = lambda *args: ("入口拒绝新稿", {"passed": False, "score": 20})
    ctrl._gcb_resolve_proj_dir = lambda task_plan, file_path: str(tmp_path)
    ctrl._gcb_persist_quality_audit_only = lambda *args: None
    result = AIControllerHelperMixin._gcb_generate_and_inspect(
        ctrl, "t", 1, {
            "task_id": "t", "project_dir": str(tmp_path),
            "quality_rules": {}, "_explicit_rewrite": True,
        },
        explicit_rewrite=True,
    )
    assert result["result"]["success"] is False
    assert Path(layout.chapter_text_path(1)).read_text(encoding="utf-8-sig") == "旧正式稿"
    assert not store.load(1).lease_owner
    assert "旧正式稿" in _build_context_ending(tmp_path)


def _rewrite_tracker():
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
    data = {
        "task_id": "t", "total_chapters": 1, "completed_chapters": 1,
        "current_chapter": 1, "failed_chapters": [],
        "chapter_summaries": [{"chapter": 1, "summary": "旧完成", "status": "completed"}],
        "split_chapters": {}, "learning_log": [], "health_check": {},
        "status": "completed", "completed_at": "old", "last_error": None,
    }
    tracker.get_progress = lambda task_id: data
    return tracker, data


def test_candidate_rewrite_preserves_completed_summary_until_acceptance():
    tracker, data = _rewrite_tracker()
    tracker.update_progress(
        task_id="t", chapter_num=1, success=None, chapter_summary="候选新稿",
    )
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["summary"] == "旧完成"
    assert data["chapter_summaries"][0]["status"] == "completed"
    assert data["pending_candidate_summaries"]["1"]["summary"] == "候选新稿"


def test_failed_rewrite_after_candidate_preserves_old_completed_and_not_failed():
    tracker, data = _rewrite_tracker()
    tracker.update_progress(task_id="t", chapter_num=1, success=None, chapter_summary="候选新稿")
    tracker.update_progress(task_id="t", chapter_num=1, success=False, error="rejected")
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["summary"] == "旧完成"
    assert data["failed_chapters"] == []
    assert "1" not in data.get("pending_candidate_summaries", {})


def test_successful_rewrite_does_not_increment_completed_twice():
    tracker, data = _rewrite_tracker()
    tracker.update_progress(task_id="t", chapter_num=1, success=None, chapter_summary="候选新稿")
    tracker.update_progress(task_id="t", chapter_num=1, success=True, chapter_summary="正式新稿")
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["summary"] == "正式新稿"
    assert data["chapter_summaries"][0]["status"] == "completed"


def test_historical_summary_without_status_is_still_formal_and_preserved():
    tracker, data = _rewrite_tracker()
    data["chapter_summaries"][0].pop("status")
    tracker.update_progress(task_id="t", chapter_num=1, success=None, chapter_summary="候选新稿")
    assert data["chapter_summaries"][0]["summary"] == "旧完成"
    tracker.update_progress(task_id="t", chapter_num=1, success=False, error="rejected")
    assert data["chapter_summaries"][0]["summary"] == "旧完成"
    assert data["failed_chapters"] == []
    assert data["completed_chapters"] == 1


def test_legacy_candidate_overwriting_completed_count_is_not_double_incremented():
    tracker, data = _rewrite_tracker()
    data["chapter_summaries"] = [{"chapter": 1, "summary": "历史候选", "status": "generated_candidate"}]
    tracker.update_progress(task_id="t", chapter_num=1, success=True, chapter_summary="正式新稿")
    assert data["completed_chapters"] == 1
    assert data["chapter_summaries"][0]["status"] == "completed"


def test_summary_reads_exclude_candidates_by_default():
    from core.progress_tracker import ProgressTracker

    tracker = ProgressTracker.__new__(ProgressTracker)
    tracker.get_progress = lambda task_id: {"chapter_summaries": [
        {"chapter": 1, "summary": "正式", "status": "completed"},
        {"chapter": 2, "summary": "候选", "status": "generated_candidate"},
    ]}
    assert [row["chapter"] for row in tracker.get_chapter_summaries("t")] == [1]


def test_previous_summary_skips_candidate_even_with_legacy_tracker_response():
    from core.context_builder import ContextBuilder

    builder = ContextBuilder.__new__(ContextBuilder)
    builder.progress_tracker = SimpleNamespace(get_chapter_summaries=lambda *args, **kwargs: [
        {"chapter": 1, "summary": "旧正式", "status": "completed"},
        {"chapter": 2, "summary": "候选", "status": "generated_candidate"},
    ])
    assert builder.get_previous_chapter_summary("t", 3) == "旧正式"
