"""Task7 剩余切片：增强维度信号口径、修订字段与死链终局。"""
from __future__ import annotations

from core.chapter_generator import ChapterGenerator
from core.quality_dimension_registry import registered_veto_ids
from core.quality_inspector import QualityInspector


def _inspector() -> QualityInspector:
    inspector = object.__new__(QualityInspector)
    inspector.log_callback = lambda message: None
    inspector.professional_log_enabled = False
    inspector.internal_log_enabled = False
    inspector.project_id = None
    inspector._log = lambda message, level="INFO": None
    return inspector


def _merge_enhanced(monkeypatch, dimensions: dict) -> dict:
    inspector = _inspector()
    monkeypatch.setattr(inspector, "_collect_enhanced_dimensions", lambda *args: dimensions)
    result = {
        "passed": True, "scores": {}, "issues": [], "suggestions": [],
        "checks": {}, "l0_violations": [], "l1_signals": [],
    }
    inspector._merge_enhanced_dimensions("正文", 1, {}, result)
    return result


def test_enhanced_dimensions_emit_l1_without_veto(monkeypatch) -> None:
    result = _merge_enhanced(monkeypatch, {
        "foreshadow_payoff": {"score": 60, "passed": False, "issue": "伏笔超期"},
        "dialogue_quality": {"score": 55, "passed": False, "level": "L0"},
        "continuity_wild": {"l0_violations": ["not_registered_veto"]},
    })

    assert result["passed"] is True
    assert set(result["l1_signals"]) == {
        "foreshadow_payoff", "dialogue_quality", "continuity_wild",
    }
    assert result["l0_violations"] == []
    assert "伏笔超期" in result["issues"]


def test_unregistered_l0_level_label_cannot_veto(monkeypatch) -> None:
    result = _merge_enhanced(monkeypatch, {
        "wild_dimension": {"level": "L0", "passed": False, "score": 20},
    })
    assert result["passed"] is True
    assert result["l0_violations"] == []
    assert result["l1_signals"] == ["wild_dimension"]


def test_only_registry_l0_from_enhanced_dimension_can_veto(monkeypatch) -> None:
    allowed = "l0_pov_confusion"
    assert allowed in registered_veto_ids()
    result = _merge_enhanced(monkeypatch, {
        "narrative_structure": {
            "score": 40, "passed": False, "l0_violations": [allowed],
        },
    })

    assert result["passed"] is False
    assert result["l0_violations"] == [allowed]
    assert result["l1_signals"] == ["narrative_structure"]


def test_enhanced_merge_preserves_existing_whitelisted_l0(monkeypatch) -> None:
    inspector = _inspector()
    monkeypatch.setattr(inspector, "_collect_enhanced_dimensions", lambda *args: {
        "dialogue_quality": {"score": 60},
    })
    existing = "l0_continuity_hard_error"
    result = {
        "passed": False, "scores": {}, "issues": [], "suggestions": [],
        "l0_violations": [existing], "l1_signals": [],
    }

    inspector._merge_enhanced_dimensions("正文", 1, {}, result)

    assert result["l0_violations"] == [existing]
    assert result["passed"] is False


def test_granular_revision_keeps_target_position_snippet_and_suggestion(monkeypatch) -> None:
    inspector = _inspector()
    item = {
        "target": "DIALOGUE", "position": 4005,
        "snippet": "“你又来了。”", "suggestion": "用动作替代重复对白",
        "issue": "对白重复",
    }

    class _Engine:
        def get_revision_suggestions(self, content, granularity):
            return [item]

    monkeypatch.setattr(
        "core.granular_revision_engine.get_granular_revision_engine",
        lambda: _Engine(),
    )
    content = "甲" * 4005 + "“你又来了。”" + "后文"
    result = {"revision_suggestions": []}
    inspector._attach_granular_revision_findings(content, result)

    finding = result["revision_suggestions"][0]
    assert finding["target"] == "DIALOGUE"
    assert finding["position"] == 4005
    assert finding["char_start"] == 4005
    assert finding["snippet"] == "“你又来了。”"
    assert finding["suggestion"] == "用动作替代重复对白"
    assert finding["window"]["start"] <= 4005 < finding["window"]["end"]


def test_a16_retry_entry_removed_and_health_check_migrated() -> None:
    assert not hasattr(ChapterGenerator, "generate_chapter_with_retry")


def test_a24_truncated_rewrite_removed() -> None:
    assert not hasattr(QualityInspector, "_rewrite_content_based_on_issues")


def test_inspect_retry_is_single_pass_compatibility_adapter() -> None:
    inspector = _inspector()
    calls = 0

    def fake_inspect(**kwargs):
        nonlocal calls
        calls += 1
        return {"overall_score": 0, "passed": False, "issues": []}

    inspector.inspect_chapter = fake_inspect
    inspector.max_retry_count = 5

    result = inspector.inspect_chapter_with_retry("正文", 1, {}, {}, None)

    assert calls == 1, "隔离适配器不得保留第二次重试链"
    assert result["success"] is False
    assert result["quality_status"] == "needs_manual_review"
    assert result["retry_count"] == 0


def _health_check_generator():
    gen = object.__new__(ChapterGenerator)
    gen._log = lambda *args, **kwargs: None
    gen.task_plan = {}
    gen.reconciliation_interval = 5
    gen._ai_controller_ref = object()
    gen.should_trigger_health_check = lambda chapter: True
    gen.health_calls = []

    def trigger(task_id, chapter_num, controller=None, task_plan=None):
        gen.health_calls.append((task_id, chapter_num, controller, task_plan))
        return {"success": False, "blocked_reason": "sticky critical"}

    gen.trigger_health_check = trigger
    gen._memory_coverage_repair = lambda *args: None
    gen._ghc_load_and_gate = lambda *args: {
        "abort": None, "state_data": {}, "world_data": {}, "conflict_data": {},
        "context": {}, "chapter_outline": {},
    }
    gen._ghc_prepare_prompt = lambda *args: {
        "prompt": "prompt", "main_char": "主角", "deep_lore_text": "",
        "highlight_directive": "", "lore_mgr": None,
    }
    gen._ghc_call_llm = lambda *args: {
        "content": "正文", "expected_words": 2000, "should_split": False,
    }
    gen._ghc_validate_content = lambda *args: {
        "abort": None, "content": "正文", "critic_result": {},
    }
    gen._ghc_inspect_quality = lambda *args: {
        "content": "正文", "quality_result": {"passed": True, "score": 80},
    }
    gen._ghc_lore_pacing_check = lambda *args: {"passed": True, "score": 80}
    gen._ghc_save_and_copy = lambda *args: {
        "save_result": {"filepath": "chapter.md"},
        "final_disk_content": "正文", "chapter_title": "标题",
    }
    gen._ghc_post_save_tracking = lambda *args: None
    gen._ghc_commit_lore = lambda *args: {"staging_entities": [], "staging_hooks": []}
    gen._ghc_post_commit_updates = lambda *args: None
    return gen


def test_a17_chunked_engine_remains_isolated_non_main_chain_tool() -> None:
    import core.chunked_generation_engine as chunked

    doc = chunked.__doc__ or ""
    assert "非主链保留" in doc and "不接入章节生成主链" in doc
    assert not hasattr(chunked, "get_chunked_generation_engine")
    assert "chunked_generation_engine" not in (
        __import__("inspect").getsource(ChapterGenerator)
    )


def test_completion_health_check_respects_interval() -> None:
    gen = _health_check_generator()
    gen.should_trigger_health_check = lambda chapter: False
    result = gen._run_completion_health_check({"success": True}, "task-1", 2, {}, None)
    assert result["success"] is True
    assert gen.health_calls == []


def test_real_generate_success_path_runs_health_check_and_preserves_block() -> None:
    gen = _health_check_generator()

    result = gen.generate_chapter("task-1", 1, {"project_dir": ""}, controller=None)

    assert result["success"] is True
    assert len(gen.health_calls) == 1
    assert gen.health_calls[0][0:2] == ("task-1", 1)
    assert result["health_check_blocked"] is True
    assert result["blocked_reason"] == "sticky critical"
