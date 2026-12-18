"""主角代词必须来自权威计划，不得让模型在重写时重新猜性别。"""
from __future__ import annotations

from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin


def _resolve(plan, state=None, world=None, conflict=None):
    return ChapterGenerationPipelineMixin._ghc_find_main_char_pronoun(
        None, plan, state or {}, world or {}, conflict or {},
    )


def test_confirmed_task_plan_pronoun_wins_over_stale_state():
    plan = {"main_character": "沈砚秋", "main_character_pronoun": "她"}
    main, pronoun = _resolve(plan, {"pronoun": "他"}, {"gender": "男"})
    assert main == "沈砚秋"
    assert pronoun == "她"


def test_gender_aliases_are_normalized_to_pronoun():
    assert _resolve({"main_character": "林默", "gender": "女"})[1] == "她"
    assert _resolve({"main_character": "林默", "main_character_gender": "male"})[1] == "他"


def test_unknown_pronoun_does_not_delegate_gender_guessing_to_model():
    directive = ChapterGenerationPipelineMixin._ghc_build_pronoun_directive(
        None, "林默", None, "都市",
    )
    assert "自主判断性别" not in directive
    assert "不得根据姓名" in directive or "禁止根据姓名" in directive
    assert "姓名" in directive and "身份" in directive


def test_placeholder_character_names_are_not_presented_as_confirmed_identity():
    from core.arc_outline_context import render_authoritative_identity
    from core.opening_reader_contract import render_opening_reader_contract

    for placeholder in ("主角", "男主", "女主角", "主人公"):
        plan = {"main_character": placeholder, "main_character_pronoun": "她"}
        opening = render_opening_reader_contract(plan)
        assert "姓名尚未确认" in opening, placeholder
        assert f"主角是谁：{placeholder}" not in opening
        identity = render_authoritative_identity(plan)
        assert "权威主角" not in identity, placeholder


def test_nested_project_plan_identity_never_falls_back_to_placeholder_anchor():
    from core.opening_reader_contract import authoritative_identity, render_opening_reader_contract

    plan = {
        "genre": "近未来都市悬疑",
        "writing_constraints": {
            "protagonist_name": "沈砚秋",
            "protagonist_pronoun": "她",
            "character_pronouns": {"沈砚秋": "她"},
        },
        "setting_ledger": {"main_character": "沈砚秋", "main_character_pronoun": "她"},
    }
    identity = authoritative_identity(plan)
    assert identity["main_character"] == "沈砚秋"
    assert identity["main_character_pronoun"] == "她"
    assert "沈砚秋" in render_opening_reader_contract(plan)
    assert "她" in render_opening_reader_contract(plan)
    assert "主角名字为：【主角】" not in render_opening_reader_contract(plan)


def test_context_anchor_merges_own_recovery_plan_and_never_uses_placeholder():
    from core.context_builder import ContextBuilder

    builder = ContextBuilder.__new__(ContextBuilder)
    builder.task_plan = {
        "project_dir": "unused", "genre": "近未来都市悬疑",
        "writing_constraints": {"protagonist_name": "沈砚秋", "protagonist_pronoun": "她"},
        "setting_ledger": {"main_character": "沈砚秋"},
    }
    builder._extract_mentioned_characters = lambda *args: []
    builder._load_and_filter_characters = lambda *args: ""
    builder.task_planner = None
    context = {"previous_summaries": [], "world_setting": "", "previous_context": "", "characters": []}
    genre = builder._ra_characters_and_anchor("task", "", context, {}, "")
    assert genre == "近未来都市悬疑"
    assert "主角名字为：【沈砚秋】" in context["previous_context"]
    assert "核心题材为：【近未来都市悬疑】" in context["previous_context"]
    assert "【主角】" not in context["previous_context"]
    assert "【通用】" not in context["previous_context"]


def test_quality_review_uses_confirmed_pronoun_not_male_default():
    from core.chapter_generation_quality_mixin import ChapterQualityCheckMixin

    review = ChapterQualityCheckMixin._quality_writing_constraints_review(
        {
            "main_character": "沈砚秋", "main_character_pronoun": "她",
            "writing_constraints": {"protagonist_pronoun": "他"},
        }, "悬疑",
    )
    assert "沈砚秋" in review
    assert "【她】" in review
    assert "【他】" not in review
