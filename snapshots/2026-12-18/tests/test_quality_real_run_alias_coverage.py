"""真实run别名样本必须恢复维度且不重复计分"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from core.quality_dimension_aliases import canonicalize_dimension_scores
from tests.test_quality_dimension_aliases import _payload


def test_run018_attempt9_real_anti_ai_alias_is_not_unknown_missing():
    canonical, aliases = canonicalize_dimension_scores({
        "anti_ai_style_and_mechanical_emotion": {"score": 90},
        "spatial_coherence_and_pov": {"score": 95},
        "emotional_transitions": {"score": 80},
    })
    assert canonical["ai_translation_and_broadcast_tone"]["score"] == 90
    assert canonical["spatial_and_pov_logic"]["score"] == 95
    assert canonical["emotional_transition"]["score"] == 80
    assert aliases["anti_ai_style_and_mechanical_emotion"] == "ai_translation_and_broadcast_tone"


def test_run017_five_real_aliases_restore_all_ten_dimensions():
    from core.quality_inspector import QualityInspector

    mapped = {
        "writing_style_and_impression": ("prose_and_immersion", 80),
        "commercial_hook_and_tension": ("commercial_hooks", 90),
        "anti_ai_routine_execution": ("anti_cliche_execution", 75),
        "ai_translation_and_mechanical_emotion": (
            "ai_translation_and_broadcast_tone", 85,
        ),
        "spatial_continuity_and_pov": ("spatial_and_pov_logic", 90),
    }
    scores = {name: {"score": score} for name, (_target, score) in mapped.items()}
    scores.update({
        "character_consistency": {"score": 70},
        "plot_pacing_and_structure": {"score": 85},
        "worldview_and_logic": {"score": 75},
        "dialogue_quality_and_interactions": {"score": 80},
        "emotional_transition_and_psychology": {"score": 80},
    })
    inspector = object.__new__(QualityInspector)
    result = inspector._parse_ai_quality_response(_payload(scores))
    dimensions = result["dimension_scores"]
    assert result["coverage"] == 1.0
    assert result["score_basis"] == "evaluated"
    assert len(dimensions) == 10
    for raw, (target, score) in mapped.items():
        assert dimensions[target]["score"] == score
        assert dimensions[target]["source_alias"] == raw
    assert result.get("unverified") == []


def test_run018_second_round_aliases_restore_commercial_and_emotion():
    canonical, aliases = canonicalize_dimension_scores({
        "commercial_appeal_and_suspense": {"score": 77},
        "transition_and_psychological_logic": {"score": 81},
    })
    assert canonical["commercial_hooks"]["score"] == 77
    assert canonical["emotional_transition"]["score"] == 81
    assert aliases["commercial_appeal_and_suspense"] == "commercial_hooks"
    assert aliases["transition_and_psychological_logic"] == "emotional_transition"


def test_run018_third_round_aliases_restore_real_missing_scores():
    canonical, aliases = canonicalize_dimension_scores({
        "commercial_hook_rhythm": {"score": 78},
        "anti_ai_translation_style": {"score": 96},
        "spatial_pov_consistency": {"score": 98},
        "emotional_psychological_logic": {"score": 94},
    })
    expected = {
        "commercial_hooks": 78,
        "ai_translation_and_broadcast_tone": 96,
        "spatial_and_pov_logic": 98,
        "emotional_transition": 94,
    }
    for target, score in expected.items():
        assert canonical[target]["score"] == score
    assert len(aliases) == 4


def test_run012_structural_aliases_restore_three_missing_dimensions():
    canonical, aliases = canonicalize_dimension_scores({
        "writing_quality_and_immersion": {"score": 90},
        "worldview_and_setting_logic": {"score": 94},
        "emotional_transitions_and_psychology": {"score": 90},
        "commercial_appeal_and_hooks": {"score": 92},
    })
    assert canonical["prose_and_immersion"]["score"] == 90
    assert canonical["worldbuilding_and_lore"]["score"] == 94
    assert canonical["emotional_transition"]["score"] == 90
    assert canonical["commercial_hooks"]["score"] == 92
    assert len(aliases) == 4
