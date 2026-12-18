"""工程计划（含 LLM 失败后的语义保底）不得把已确认女主写成“他”。"""
from __future__ import annotations

from core.project_plan_builder import ProjectPlanBuilder


def _spec():
    return {
        "title": "雨夜修件人", "genre": "近未来都市悬疑",
        "main_character": "沈砚秋", "main_character_pronoun": "她",
        "total_chapters": 8, "words_per_chapter": 2500,
        "core_details": ["旧物修复师通过旧物发现案件线索"],
    }


def test_semantic_fallback_preserves_confirmed_pronoun():
    builder = ProjectPlanBuilder()
    plan = builder._build_semantic_fallback_plan(_spec(), "injected failure")
    constraints = plan["writing_constraints"]
    assert constraints["protagonist_name"] == "沈砚秋"
    assert constraints["protagonist_pronoun"] == "她"


def test_llm_writing_constraints_cannot_override_confirmed_identity():
    builder = ProjectPlanBuilder()
    plan = {"writing_constraints": {
        "protagonist_name": "错误姓名", "protagonist_pronoun": "他",
    }}
    locked = builder._lock_authoritative_identity(plan, _spec())
    assert locked["writing_constraints"]["protagonist_name"] == "沈砚秋"
    assert locked["writing_constraints"]["protagonist_pronoun"] == "她"


def test_confirmed_pronoun_also_overrides_character_pronoun_map():
    """真实 run_012：protagonist_pronoun 为空且 character_pronouns[主角]=他。"""
    builder = ProjectPlanBuilder()
    plan = {"writing_constraints": {
        "protagonist_name": "沈砚秋", "protagonist_pronoun": "",
        "character_pronouns": {"沈砚秋": "他", "老陈": "他"},
    }}
    locked = builder._lock_authoritative_identity(plan, _spec())
    constraints = locked["writing_constraints"]
    assert constraints["protagonist_pronoun"] == "她"
    assert constraints["character_pronouns"]["沈砚秋"] == "她"
    assert constraints["character_pronouns"]["老陈"] == "他"


def test_extract_characters_never_turns_summary_fragments_into_names():
    from core.context_builder import ContextBuilder

    builder = ContextBuilder.__new__(ContextBuilder)
    summaries = [{
        "summary": "沈砚秋在维修间发现异常。秋暂时性失忆，中拼凑出记忆碎片，她利用对义肢的直觉追查。",
    }]
    outline = [{"characters": ["沈砚秋", "老陈"], "summary": "沈砚秋与老陈交换证据。"}]
    names = builder._extract_mentioned_characters(summaries, outline, project_plan={
        "main_character": "沈砚秋",
        "writing_constraints": {"protagonist_name": "沈砚秋"},
        "characters": [{"name": "老陈"}],
    })
    assert set(names) == {"沈砚秋", "老陈"}
    assert len(names) == 2


def test_semantic_fallback_does_not_guess_unknown_pronoun_from_name():
    spec = _spec()
    spec.pop("main_character_pronoun")
    plan = ProjectPlanBuilder()._build_semantic_fallback_plan(spec)
    assert plan["writing_constraints"]["protagonist_pronoun"] in {"", "未确认"}
