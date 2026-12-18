"""弧路径 accepted 副作用、失败不可采纳与重启补偿。"""
from __future__ import annotations

import types

from core.ai_controller_helpers import AIControllerHelperMixin
from tests.test_arc_rewrite_loop import _ArcHost, _Generator, _Inspector, _plan


def _emit(host, generated, content="上一版完整正文"):
    host._gcba_emit_chapter(
        _plan(), "task-arc-rewrite", 1, content, {"word_count": len(content)},
        80, generated, 1, 1,
    )


def test_arc_accepted_uses_application_event_and_lore_hooks_once(monkeypatch):
    import core.ai_controller_helpers as helpers
    from core.chapter_application_service import ChapterApplicationService

    commit = {"accepted": True, "event_id": "evt-1", "content_hash": "hash-1", "state_version": 3}
    monkeypatch.setattr(helpers, "_commit_arc_chapter", lambda *_args: commit)
    published, lore = [], []
    monkeypatch.setattr(
        ChapterApplicationService, "publish_accepted_events",
        lambda self, chapter, content, generation_res, commit_result, **kw:
            published.append((chapter, commit_result.get("event_id"))),
    )
    monkeypatch.setattr(
        ChapterApplicationService, "on_accepted",
        lambda self, chapter, content, generation_res: lore.append(chapter),
    )
    host = _ArcHost(_Inspector([85]), _Generator())
    host._save_state_files = lambda *_args: None
    host._append_thinking_log = lambda *_args: None
    host._post_chapter_success = types.MethodType(AIControllerHelperMixin._post_chapter_success, host)
    generated: list[dict] = []

    _emit(host, generated)

    assert published == [(1, "evt-1")], generated
    assert lore == [1]
    assert generated[0]["commit_result"]["event_id"] == "evt-1"


def test_arc_six_piece_persistence_receives_actual_project_and_content(monkeypatch, tmp_path):
    import core.ai_controller_helpers as helpers

    commit = {"accepted": True, "event_id": "evt-1", "content_hash": "hash-1", "state_version": 3}
    monkeypatch.setattr(helpers, "_commit_arc_chapter", lambda *_args: commit)
    host = _ArcHost(_Inspector([85]), _Generator())
    calls = []
    host._gcba_persist_six_piece = lambda *args, **kwargs: calls.append((args, kwargs))
    host._post_chapter_success = lambda *_args, **_kwargs: {"chapter": 1, "success": True}
    generated = []
    plan = {**_plan(), "project_dir": str(tmp_path)}

    host._gcba_emit_chapter(
        plan, "task-arc-rewrite", 1, "真实弧正文", {"word_count": 5},
        80, generated, 1, 1,
    )

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert kwargs == {}
    assert args[0] is plan
    assert args[0]["project_dir"] == str(tmp_path)
    assert args[1] == 1
    assert args[2] == "真实弧正文"
    assert args[3] == "真实弧正文"
    assert args[4]["content"] == "真实弧正文"
    assert args[5]["score"] == 85


def test_rewrite_generation_timeout_cannot_commit_old_high_score(monkeypatch):
    monkeypatch.setattr("core.ai_controller_helpers.opening_rewrite_budget", lambda *_: 1)
    old_content = "\n\n".join(
        f"第{i}段，沈砚秋检查义肢的第{i}组线路，发现编号{i}的异常记录，决定继续追查。"
        for i in range(1, 45)
    )
    monkeypatch.setattr(
        "core.chapter_generation_commit.preserve_rejected_candidate",
        lambda *_args: "candidate:old",
    )
    generator = _Generator()

    def failed_generate(**kwargs):
        generator.calls.append(kwargs)
        return {"success": False, "error_type": "rewrite_failed", "error": "wall clock timeout"}

    generator.generate_chapter = failed_generate
    monkeypatch.setattr(
        "core.arc_chapter_rewrite._reattach_findings",
        lambda inspection, *_args: inspection.update({
            "score": 88, "overall_score": 88, "passed": False, "l1_signals": ["emotion_arc"],
            "identity_findings": [{"requires_review": True, "issue": "代词冲突", "evidence": "她问自己"}],
        }),
    )
    host = _ArcHost(_Inspector([40]), generator)
    generated: list[dict] = []

    _emit(host, generated, old_content)

    assert host.saved == [], generated
    assert generated[0]["success"] is False
    assert generated[0]["quality_passed"] is False
    assert generated[0]["quality_status"] in {"needs_review", "failed"}
    assert generated[0]["error_type"] == "rewrite_failed"
    assert generated[0]["candidate_preserved"] is True


def test_existing_accepted_chapter_skip_compensates_pending_events(monkeypatch):
    from core.chapter_application_service import ChapterApplicationService

    host = _ArcHost(_Inspector([85]), _Generator())
    host._chapter_exists = lambda *_args: True
    host._first_nonempty_file = lambda *_args: "chapter.md"
    compensated = []
    monkeypatch.setattr(
        ChapterApplicationService, "compensate_accepted_chapter",
        lambda self, chapter: compensated.append(chapter) or True,
    )

    skipped = host._gcb_skip_or_delete_existing(
        "task-arc-rewrite", _plan(), 1, "C:/project", False,
    )

    assert skipped is True
    assert compensated == [1]


def test_missing_progress_file_uses_accepted_chapter_state(tmp_path):
    from core.ai_controller_helpers import _bf_missing_completed_chapters
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "已接受正文")
    running = store.start_run(1, expected_version=legacy.version, run_id="r", fencing_token="f", lease_seconds=600)
    candidate = store.write_candidate(1, expected_version=running.version, run_id="r", fencing_token="f", content="已接受正文")
    store.commit_candidate(
        1, expected_version=candidate.version, run_id="r", fencing_token="f",
        content_hash=candidate.candidate_hash, quality_status="passed",
    )
    plan = {"task_id": "t", "project_dir": str(tmp_path)}

    class Tracker:
        def get_completed_chapter_numbers(self, *_args, **_kwargs):
            return set()

    assert _bf_missing_completed_chapters(type("C", (), {"progress_tracker": Tracker()})(), "t", plan, 2) == [2]

    state = store.load(1)
    state.transition_quality("needs_review")
    store._save_next_version(state)
    assert _bf_missing_completed_chapters(type("C", (), {"progress_tracker": Tracker()})(), "t", plan, 2) == [1, 2]


def test_batch_force_overwrite_is_visible_to_chapter_service(monkeypatch):
    from core.ai_controller_helpers import AIControllerHelperMixin

    host = _ArcHost(_Inspector([85]), _Generator())
    captured = {}
    host._gcb_generation_permission = lambda plan: None
    host._gcb_ensure_project_dir = lambda task_id, plan: "C:/project"
    host._gcb_book_run_enabled = lambda plan, force: False
    host._should_generate_by_arc = lambda *args: False
    host._gcb_skip_or_delete_existing = lambda *args: False
    host._gcb_interrupt_guard = lambda *args: None

    def generate(task_id, chapter, plan, **kwargs):
        captured.update(plan)
        return {"result": {"chapter": chapter, "success": False, "error_type": "stop"}}

    host._gcb_generate_and_inspect = generate
    host._gcb_inprogress_failed = lambda *args, **kwargs: {"status": "stopped"}
    AIControllerHelperMixin._generate_chapters_batch(host, _plan(), 1, 1, True)
    assert captured["force_overwrite"] is True


def test_arc_content_cleaner_removes_director_note():
    from core.plot_arc_generator import PlotArcGenerator

    gen = PlotArcGenerator.__new__(PlotArcGenerator)
    gen._strip_scaffold_lines = lambda text: text
    cleaned = gen._clean_generated_content(
        "<director_note>导演推演不得留给读者</director_note>\n\n她推开门，走进雨里。",
    )
    assert "director_note" not in cleaned
    assert "导演推演" not in cleaned
    assert "她推开门" in cleaned
