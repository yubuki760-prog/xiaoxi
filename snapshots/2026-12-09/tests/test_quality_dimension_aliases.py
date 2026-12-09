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
