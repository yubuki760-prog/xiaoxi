"""代词风险预警与已确认混用必须使用同一证据裁决。"""
from __future__ import annotations


def test_call0498_explicit_no_violation_warning_is_audited_without_redline_penalty():
    from core.quality_parse_penalties import _psr_apply_red_lines

    warning = {
        "rule_id": "pronoun_schizophrenia",
        "character": "沈砚秋",
        "issue": "代词混用（她/他）",
        "quote": "说话的男人...他是个微胖的中年人...",
        "penalty": -30,
        "risk_level": "warning",
        "reason": "主角为女性，全文应统一使用‘她’；但设定中未明确男配角性别却混用或暗示男性（如‘他是个微胖的中年人’），若后续出现代词漂移将扣分。目前仅检查到主角代词‘她’使用正确，未发现明显错误，此条作为警告保留以防后续风险。",
    }
    data = {"red_lines_violations": [warning], "issues": []}

    assert _psr_apply_red_lines(data, {"pronoun_schizophrenia": -30}) == 0
    assert data["issues"] == []
    assert data["red_line_warnings"][0]["rule_id"] == "pronoun_schizophrenia"


def test_actual_pronoun_mix_with_warning_label_still_receives_redline_penalty():
    from core.quality_parse_penalties import _psr_apply_red_lines

    violation = {
        "rule_id": "pronoun_schizophrenia", "character": "沈砚秋",
        "issue": "代词混用", "quote": "她抬起头，他随后离开。",
        "risk_level": "warning", "reason": "已确认同一主角前后由她漂移为他。",
    }
    data = {"red_lines_violations": [violation], "issues": []}

    assert _psr_apply_red_lines(data, {"pronoun_schizophrenia": -30}) == -30
    assert len(data["issues"]) == 1


def test_call0498_real_shape_through_inspector_restores_coverage_and_skips_false_redline():
    import json

    from core.quality_inspector import QualityInspector

    warning = {
        "rule_id": "pronoun_schizophrenia", "character": "沈砚秋",
        "issue": "代词混用（她/他）", "quote": "说话的男人...他是个微胖的中年人...",
        "penalty": -30,
        "reason": "主角为女性；但设定中未明确男配角性别却混用或暗示男性，若后续出现代词漂移将扣分。目前仅检查到主角代词‘她’使用正确，未发现明显错误，此条作为警告保留以防后续风险。",
    }
    aliases = {
        "writing_style_and_immersion": 88,
        "worldview_and_logic_consistency": 90,
        "narrative_tension_and_hook": 75,
        "dialogue_quality_and_interaction": 85,
        "anti_ai_and_natural_flow": 90,
        "spatial_coherence_and_pov_restriction": 92,
        "emotional_transition_and_psychology": 85,
    }
    scores = {
        "character_consistency": {"score": 95},
        "plot_pacing_and_structure": {"score": 80},
        **{name: {"score": score} for name, score in aliases.items()},
    }
    raw = json.dumps({
        "red_lines_violations": [warning], "l0_violations": [],
        "dimension_scores": scores, "overall_score": 84, "passed": True,
        "issues": [], "suggestions": [],
    }, ensure_ascii=False)

    result = object.__new__(QualityInspector)._parse_ai_quality_response(raw)

    assert result["coverage"] == 0.92
    assert result["score_audit"]["red_line_penalty"] == 0
    assert result["score"] >= 80
    assert result["passed"] is True
    assert [item["id"] for item in result["unverified"]] == ["ai_translation_and_broadcast_tone"]


def test_existing_mix_is_not_exempt_even_when_reason_also_mentions_future_warning():
    from core.quality_parse_penalties import _psr_apply_red_lines

    violation = {
        "rule_id": "pronoun_schizophrenia", "character": "沈砚秋",
        "issue": "代词混用", "quote": "她抬起头，他随后离开。",
        "reason": "目前已存在混用；若后续继续漂移将进一步扣分，此条作为警告保留。",
    }
    data = {"red_lines_violations": [violation], "issues": []}

    assert _psr_apply_red_lines(data, {"pronoun_schizophrenia": -30}) == -30
