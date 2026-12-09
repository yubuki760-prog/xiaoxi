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


def test_quality_review_uses_confirmed_pronoun_not_male_default():
    from core.chapter_generation_quality_mixin import ChapterQualityCheckMixin

    review = ChapterQualityCheckMixin._quality_writing_constraints_review(
        {"main_character": "沈砚秋", "main_character_pronoun": "她"}, "悬疑",
    )
    assert "沈砚秋" in review
    assert "【她】" in review
    assert "【他】" not in review
