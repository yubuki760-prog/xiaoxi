# tests/test_demand_fidelity_gen_prompt.py
"""需求漂移批2：问题④narrative_pov 进生成 prompt、⑤writing_style 键断裂、⑥words_per_chapter 默认值三套不一致。

红线（软约束三段句式）：意图 + 参考带 ±10% + 容忍豁免——只做保真与归一，不制造新硬约束。
"""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _assemble(task_plan: dict) -> str:
    from core.prompt_architecture_engine import PromptArchitecture

    arch = PromptArchitecture.from_chapter_prompt_data(
        chapter_num=1,
        task_plan=task_plan,
        context={},
        chapter_outline={"title": "第一章", "summary": "开端。"},
        log_callback=None,
    )
    return arch.assemble()


class _StubLog:
    def _log(self, *args, **kwargs):
        return None


# ---------- 问题④ narrative_pov 到达生成端 ----------

def test_p4_pov_injected_when_non_empty():
    text = _assemble({"genre": "仙侠", "style": "古典", "narrative_pov": "第一人称", "words_per_chapter": 2500})
    assert "第一人称" in text


def test_p4_pov_absent_when_empty_not_new_hard_constraint():
    text = _assemble({"genre": "仙侠", "style": "古典", "narrative_pov": "", "words_per_chapter": 2500})
    assert "叙事人称" not in text


def test_p4_chapter_prompt_no_autonomous_pov_mandate():
    src = (PROJECT_ROOT / "core" / "chapter_generator.py").read_text(encoding="utf-8")
    assert "自主判断视角" not in src  # 硬约束措辞已软化为三段句式
    assert "默认遵循既定叙事人称" in src


# ---------- 问题⑤ writing_style 键断裂 ----------

def test_p5_writing_style_reaches_constraint_line():
    text = _assemble({"genre": "仙侠", "writing_style": "冷峻克制", "narrative_pov": "第三人称", "words_per_chapter": 2500})
    assert "风格：冷峻克制" in text
    assert "风格：自然流畅" not in text


def test_p5_merged_spec_style_prefers_writing_style():
    from core.ai_controller import AIController

    merged = AIController._apc_build_merged_spec(
        _StubLog(), {"writing_style": "冷峻克制"}, 2500, 2500, 40
    )
    assert merged["style"] == "冷峻克制"
    assert merged["writing_style"] == "冷峻克制"


# ---------- 问题⑥ words_per_chapter 默认值单源 + 反推方向 ----------

def test_p6_default_words_per_chapter_single_source():
    from core.writing_constants import DEFAULT_WORDS_PER_CHAPTER

    assert DEFAULT_WORDS_PER_CHAPTER == 2500


def test_p6_missing_wpc_derives_chapters_from_default():
    from core.task_planner import TaskPlanner
    from core.writing_constants import DEFAULT_WORDS_PER_CHAPTER

    tp = TaskPlanner.__new__(TaskPlanner)
    tp._log = lambda *a, **k: None
    tp.status_enum = {"planned": "计划中"}
    plan = tp._local_parse_fallback("写一本总字数10万字的仙侠小说", "t1")
    assert plan["total_word_count"] == 100000
    assert plan["words_per_chapter"] == DEFAULT_WORDS_PER_CHAPTER
    assert plan["total_chapters"] == 40  # 10w ÷ 2500 = 40 章，不再默认 10 章平摊


def test_p6_explicit_wpc_not_clobbered_by_total():
    from core.task_planner import TaskPlanner

    tp = TaskPlanner.__new__(TaskPlanner)
    tp._log = lambda *a, **k: None
    tp.status_enum = {"planned": "计划中"}
    plan = tp._local_parse_fallback("写30章，每章3000字，总字数10万字的仙侠小说", "t1")
    assert plan["total_chapters"] == 30
    assert plan["words_per_chapter"] == 3000  # 显式每章字数不被总字数平摊覆盖


def test_local_fallback_main_character_stops_at_clause_boundary():
    from core.task_planner import TaskPlanner

    tp = TaskPlanner.__new__(TaskPlanner)
    tp._log = lambda *a, **k: None
    tp.status_enum = {"planned": "计划中"}
    cases = [
        ("写一本悬疑小说，主角叫林默，是一名刑警，共40章", "林默"),
        ("主角叫苏晚；她是法医。写30章", "苏晚"),
        ("主人公叫林默，故事发生在山城", "林默"),
        ("主角叫林默是一名刑警", "林默"),
        ("主角叫何为，故事发生在山城", "何为"),
        ("主角叫林是一名刑警", "林"),
        ("主角是陆川，故事发生在山城", "陆川"),
        ("主角是一名刑警，故事发生在山城", ""),
        ("主角为顾言：从边城起步", "顾言"),
    ]
    for prompt, expected in cases:
        plan = tp._local_parse_fallback(prompt, "t1")
        assert plan["main_character"] == expected, prompt
