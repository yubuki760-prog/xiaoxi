"""章纲来源、失败显式化与确认前验证契约。"""
from __future__ import annotations


def _engine():
    from core.hierarchical_outline_engine import HierarchicalOutlineOrchestrator

    engine = HierarchicalOutlineOrchestrator()
    engine._stats = {"llm_calls": 0, "llm_failures": 0}
    return engine


def _params():
    return {"complexity_level": "medium", "constraint_text": "", "genre": "悬疑",
            "title": "测试", "main_character": "沈砚秋"}


def test_all_placeholder_chapters_fail_outline_validation():
    engine = _engine()
    engine._master_outline = {
        "core_conflict": {"main_conflict": "x"}, "pacing_strategy": {},
        "volume_plan": [], "thematic_arc": {}, "narrative_structure": {},
    }
    engine._volume_outlines = [{
        "volume_num": 1, "volume_name": "卷", "volume_goal": "x",
        "key_milestones": [], "character_arcs": [], "estimated_chapters": 2,
    }]
    engine._chapters = [
        {"chapter_num": i, "title": f"第{i}章", "summary": "新的环境遇到挑战",
         "key_scenes": ["主要场景"], "volume_num": 1, "_generated_by": "rule_fallback"}
        for i in (1, 2)
    ]
    validation = engine._run_validation({"main_character": "沈砚秋", "genre": "悬疑", "total_chapters": 2})
    assert validation["passed"] is False
    assert validation["checks"]["chapter_provenance"]["passed"] is False
    assert validation["fallback_stats"]["fallback_ratio"] == 1.0
    assert any("占位" in issue or "兜底" in issue for issue in validation["issues"])


def test_chapter_batch_timeout_splits_until_single_chapter_succeeds():
    import re

    engine = _engine()

    def fake_call(**kwargs):
        request = kwargs["messages"][-1]["content"]
        match = re.search(r"请生成第(\d+)(?:-(\d+))?章", request)
        start = int(match.group(1))
        end = int(match.group(2) or start)
        if end > start:
            return {"success": False, "error": "wall-clock timeout"}
        return {"success": True, "content": {"chapters": [{
            "chapter_num": start, "title": "物证", "summary": "修复旧物时发现可验证的案件线索",
            "key_scenes": ["检查旧物"],
        }]}}

    engine._call_ollama_json = fake_call
    chapters = engine._generate_chapters_for_volume(1, {}, 1, 2, _params(), [])
    assert [ch["chapter_num"] for ch in chapters] == [1, 2]
    assert all(ch.get("_generated_by") != "rule_fallback" for ch in chapters)


def test_single_chapter_outline_failure_is_explicit_not_template_success():
    engine = _engine()
    engine._call_ollama_json = lambda **kwargs: {"success": False, "error": "timeout"}
    try:
        engine._generate_chapters_for_volume(1, {}, 1, 1, _params(), [])
    except RuntimeError as exc:
        assert "第1章" in str(exc) and "timeout" in str(exc)
    else:
        raise AssertionError("单章章纲失败必须显式报错，禁止规则模板冒充成功")


def test_compatible_outline_preserves_placeholder_provenance():
    engine = _engine()
    engine._chapters = [{"chapter_num": 1, "title": "第1章", "summary": "挑战",
                         "_generated_by": "rule_fallback"}]
    engine._master_outline = {}
    engine._volume_outlines = []
    engine._validation = {"passed": False}
    outline = engine._build_compatible_outline({
        "title": "测试", "genre": "悬疑", "words_per_chapter": 2500,
    })
    assert outline["chapters"][0]["_generated_by"] == "rule_fallback"
    assert outline["_hierarchical_meta"]["validation"]["passed"] is False


def test_orchestrator_returns_validation_failure_without_writing_machine_outline(tmp_path):
    from core.outline_generation_orchestration_mixin import OutlineGenerationOrchestrationMixin

    class Host(OutlineGenerationOrchestrationMixin):
        def _log(self, *args, **kwargs):
            pass

    result = Host()._gho_finalize_hierarchical(
        True,
        {"success": False, "validation": {"passed": False, "issues": ["8 章为规则占位"]}},
        "task_1", {}, str(tmp_path), str(tmp_path), "书名", "悬疑",
        2500, 1, None,
    )
    assert result["success"] is False
    assert result["status"] == "outline_validation_failed"
    assert not (tmp_path / "machine_outline.json").exists()


def test_volume_only_outline_with_real_volumes_is_not_rejected_as_zombie():
    from core.outline_confirmation_guard import validation_error

    outline = {"volume_only": True, "chapters": [], "volumes": [{
        "volume_num": 1, "volume_name": "第一卷", "volume_goal": "追查旧物线索",
        "key_milestones": ["发现物证"],
    }]}
    assert validation_error(outline) == ""
    assert validation_error({"chapters": [], "volumes": []}) != ""


def test_generic_default_summary_is_marked_and_rejected():
    from core.hierarchical_outline_engine import HierarchicalOutlineOrchestrator
    from core.outline_confirmation_guard import validation_error

    engine = HierarchicalOutlineOrchestrator()
    cleaned = engine._clean_chapter_batch([{
        "chapter_num": 1, "title": "", "summary": "", "key_scenes": [],
    }], 1, 1, 1, allow_fill=False)
    assert cleaned[0].get("_generated_by") == "normalization_fallback"
    assert "占位" in validation_error({"chapters": cleaned})


def test_traditional_short_outline_returns_failure_before_machine_write():
    from core.outline_traditional_generator_mixin import OutlineTraditionalGeneratorMixin

    class Host(OutlineTraditionalGeneratorMixin):
        def _log(self, *args, **kwargs):
            pass

    host = Host()
    host._gho_trad_supplement_chapters = lambda *args: None
    result = host._gho_trad_finalize_chapters(
        "t1", [{"chapter_num": 1, "title": "真实章", "summary": "具体事件"}],
        2, "书", "悬疑", 2500, "unused", None,
    )
    assert result["success"] is False
    assert result["status"] == "outline_incomplete"
    assert result["actual_total"] == 1
