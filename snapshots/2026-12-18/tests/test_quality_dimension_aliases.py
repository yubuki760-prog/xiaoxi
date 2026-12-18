"""真实模型常用维度别名必须进入权威评分；未知维度仍不得计权。"""
from __future__ import annotations

import json

from core.quality_dimension_aliases import canonicalize_dimension_scores
from core.quality_scoring_rules import parse_scoring_result


def _payload(scores: dict) -> str:
    return json.dumps({
        "overall_score": 84, "passed": False,
        "dimension_scores": scores, "issues": [], "suggestions": [],
    }, ensure_ascii=False)


def test_real_run006_alias_sample_raises_coverage_without_duplicate_weight():
    scores = {
        "character_consistency": {"score": 92},
        "plot_pacing_and_structure": {"score": 85},
        "writing_style_immersion": {"score": 88},
        "worldview_consistency": {"score": 90},
        "commercial_appeal_hooks": {"score": 82},
        "dialogue_quality": {"score": 90},
        "anti_ai_tone": {"score": 85},
        "spatial_coherence": {"score": 90},
    }
    canonical, aliases = canonicalize_dimension_scores(scores)
    assert canonical["prose_and_immersion"]["score"] == 88
    assert canonical["worldbuilding_and_lore"]["score"] == 90
    assert canonical["commercial_hooks"]["score"] == 82
    assert canonical["dialogue_and_interaction"]["score"] == 90
    assert canonical["anti_cliche_execution"]["score"] == 85
    assert canonical["spatial_and_pov_logic"]["score"] == 90
    assert len(aliases) == 6

    result = parse_scoring_result(_payload(canonical))
    assert result["coverage"] >= 0.70
    assert result["score_basis"] == "partial"
    assert result["dimension_scores"]["prose_and_immersion"]["score"] == 88
    assert result["score_audit"]["raw_base_score"] > 80


def test_inspector_parse_entry_uses_alias_coverage():
    from core.quality_inspector import QualityInspector

    scores = {
        "character_consistency": {"score": 92},
        "plot_pacing_and_structure": {"score": 85},
        "writing_style_immersion": {"score": 88},
        "worldview_consistency": {"score": 90},
        "commercial_appeal_hooks": {"score": 82},
        "dialogue_quality": {"score": 90},
        "anti_ai_tone": {"score": 85},
        "spatial_coherence": {"score": 90},
    }
    inspector = object.__new__(QualityInspector)
    result = inspector._parse_ai_quality_response(_payload(scores))
    assert result["coverage"] >= 0.70
    assert result["dimension_scores"]["prose_and_immersion"]["score"] == 88


def test_canonical_key_wins_and_unknown_dimension_is_not_counted():
    scores = {
        "prose_and_immersion": {"score": 71},
        "writing_style_immersion": {"score": 99},
        "unknown_future_dimension": {"score": 100},
    }
    canonical, aliases = canonicalize_dimension_scores(scores)
    assert canonical["prose_and_immersion"]["score"] == 71
    assert "unknown_future_dimension" not in canonical
    assert aliases["writing_style_immersion"] == "prose_and_immersion"


def test_alias_preserves_original_key_in_evidence():
    canonical, aliases = canonicalize_dimension_scores({
        "worldview_consistency": {"score": 90, "comment": "自然"},
    })
    assert canonical["worldbuilding_and_lore"]["source_alias"] == "worldview_consistency"
    assert aliases["worldview_consistency"] == "worldbuilding_and_lore"


def test_run013_worldview_and_logic_alias_restores_world_dimension():
    canonical, aliases = canonicalize_dimension_scores({
        "worldview_and_logic": {"score": 95, "comment": "设定自洽"},
        "spatial_coherence_and_pov": {"score": 90},
    })
    assert canonical["worldbuilding_and_lore"]["score"] == 95
    assert canonical["spatial_and_pov_logic"]["score"] == 90
    assert aliases["worldview_and_logic"] == "worldbuilding_and_lore"


def test_run001_ch3_real_model_keys_restore_three_scored_dimensions():
    scores = {
        "commercial_payoff_and_hooks": {"score": 72},
        "anti_ai_and_de_cliche": {"score": 85},
        "emotion_transition_and_psychology": {"score": 86},
    }
    result = parse_scoring_result(_payload(scores))
    dimensions = result["dimension_scores"]
    assert dimensions["commercial_hooks"]["score"] == 72
    assert dimensions["anti_cliche_execution"]["score"] == 85
    assert dimensions["emotional_transition"]["score"] == 86
    assert all(
        item.get("id") not in {"commercial_hooks", "anti_cliche_execution", "emotional_transition"}
        for item in result.get("not_evaluated", [])
    )


def test_run018_attempt11_real_aliases_restore_world_and_translation_scores():
    canonical, aliases = canonicalize_dimension_scores({
        "worldview_logic_and_consistency": {"score": 95},
        "ai_translation_and_broadcast_style": {"score": 95},
        "spatial_continuity_and_pov_restriction": {"score": 95},
        "emotional_transitions_and_psychology": {"score": 85},
    })
    assert canonical["worldbuilding_and_lore"]["score"] == 95
    assert canonical["ai_translation_and_broadcast_tone"]["score"] == 95
    assert canonical["spatial_and_pov_logic"]["score"] == 95
    assert canonical["emotional_transition"]["score"] == 85
    assert len(aliases) == 4


def test_run017_real_call0036_five_aliases_restore_full_weight_not_quality_pass():
    scores = {
        "character_consistency": {"score": 70},
        "plot_pacing_and_structure": {"score": 85},
        "writing_style_and_impression": {"score": 80},
        "worldview_and_logic": {"score": 75},
        "commercial_hook_and_tension": {"score": 90},
        "dialogue_quality_and_interactions": {"score": 80},
        "anti_ai_routine_execution": {"score": 75},
        "ai_translation_and_mechanical_emotion": {"score": 85},
        "spatial_continuity_and_pov": {"score": 90},
        "emotional_transition_and_psychology": {"score": 80},
    }
    result = parse_scoring_result(_payload(scores))
    dimensions = result["dimension_scores"]
    assert result["coverage"] == 1.0
    assert result["evaluated_weight"] == result["total_weight"]
    assert dimensions["prose_and_immersion"]["score"] == 80
    assert dimensions["commercial_hooks"]["score"] == 90
    assert dimensions["anti_cliche_execution"]["score"] == 75
    assert dimensions["ai_translation_and_broadcast_tone"]["score"] == 85
    assert dimensions["spatial_and_pov_logic"]["score"] == 90
    assert all(item.get("reason") != "模型返回了未注册维度；未映射前不计权、不计分"
               for item in result.get("unverified", []))


def test_run013_real_2314_aliases_restore_three_dimensions_without_duplicate_score():
    canonical, aliases = canonicalize_dimension_scores({
        "worldview_and_logic_consistency": {"score": 90},
        "narrative_tension_and_hook": {"score": 82},
        "anti_ai_and_natural_flow": {"score": 90},
    })
    assert canonical["worldbuilding_and_lore"]["score"] == 90
    assert canonical["commercial_hooks"]["score"] == 82
    assert canonical["anti_cliche_execution"]["score"] == 90
    assert "ai_translation_and_broadcast_tone" not in canonical
    assert len(aliases) == 3


def test_run018_ch1_rewrite_two_new_aliases_map_to_authoritative_dimensions():
    """GI-20261214-191506：run018 首章重写出现的两个新别名必须进入权威评分。"""
    canonical, aliases = canonicalize_dimension_scores({
        "character_consistency": {"score": 88},
        "commercial_appeal_and_suspense": {"score": 85},
        "transition_and_psychological_logic": {"score": 80},
    })
    assert canonical["commercial_hooks"]["score"] == 85
    assert canonical["emotional_transition"]["score"] == 80
    assert aliases["commercial_appeal_and_suspense"] == "commercial_hooks"
    assert aliases["transition_and_psychological_logic"] == "emotional_transition"


def test_run018_ch3_real_model_aliases_enter_authoritative_scores():
    """GI-20261214-191506：run018 第3章真实别名不得整项落成未评估。"""
    result = parse_scoring_result(_payload({
        "emotional_logic_and_transition": {"score": 75},
        "anti_ai_style_execution": {"score": 82},
    }))
    assert result["dimension_scores"]["emotional_transition"]["score"] == 75
    assert result["dimension_scores"]["anti_cliche_execution"]["score"] == 82
    assert all(
        item.get("id") not in {"emotional_logic_and_transition", "anti_ai_style_execution"}
        for item in result.get("unverified", [])
    )


def test_run001_attempt2_prose_imagery_alias_maps_to_authoritative_dimension():
    """GI-20261217-015733：真实模型返回 prose_imagery_and_immersion 不得落成未评估。"""
    result = parse_scoring_result(_payload({
        "character_consistency": {"score": 90},
        "plot_pacing_and_structure": {"score": 88},
        "prose_imagery_and_immersion": {"score": 86, "comment": "画面感强"},
    }))
    assert result["dimension_scores"]["prose_and_immersion"]["score"] == 86
    assert result["dimension_scores"]["prose_and_immersion"]["source_alias"] == "prose_imagery_and_immersion"
    assert all(
        item.get("id") != "prose_and_immersion" for item in result.get("not_evaluated", [])
    )
    assert all(
        item.get("id") != "prose_imagery_and_immersion" for item in result.get("unverified", [])
    )
