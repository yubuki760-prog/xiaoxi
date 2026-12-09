"""显式锁定的卷数不得被 LLM 的 volume_plan 静默覆盖。"""
from core.hierarchical_outline_engine import (
    HierarchicalOutlineOrchestrator,
    resolve_volume_count,
)


def test_explicit_locked_one_volume_wins_over_llm_suggestion():
    plan = {"total_chapters": 8, "total_volumes": 1,
            "_number_sources": {"total_volumes": {"locked": True}}}
    params = {"total_chapters": 8, "volume_count": 1}
    assert resolve_volume_count(plan, params, {"volume_plan": [{}, {}]}) == 1


def test_explicit_unlocked_volume_is_respected_but_not_called_locked():
    plan = {"total_chapters": 8, "total_volumes": 1}
    params = {"total_chapters": 8, "volume_count": 1}
    assert resolve_volume_count(plan, params, {"volume_plan": [{}, {}]}) == 1


def test_absent_explicit_volume_allows_master_suggestion():
    plan = {"total_chapters": 8}
    params = {"total_chapters": 8, "volume_count": 1}
    assert resolve_volume_count(plan, params, {"volume_plan": [{}, {}]}) == 2


def test_extract_parameters_records_explicit_volume():
    engine = HierarchicalOutlineOrchestrator()
    engine._task_plan = {"title": "t", "genre": "悬疑", "total_chapters": 8,
                         "total_volumes": 1}
    engine._constraint_packet = {}
    params = engine._extract_parameters()
    assert params["volume_count"] == 1


def test_outline_parameters_carry_confirmed_protagonist_pronoun():
    engine = HierarchicalOutlineOrchestrator()
    engine._task_plan = {
        "title": "雨夜修件人", "genre": "悬疑", "main_character": "沈砚秋",
        "main_character_pronoun": "她", "total_chapters": 8,
    }
    engine._constraint_packet = {}
    params = engine._extract_parameters()
    assert params["main_character"] == "沈砚秋"
    assert params["main_character_pronoun"] == "她"
    assert "她" in params["main_character_identity"]
    assert "不得" in params["main_character_identity"]
