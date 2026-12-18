"""Task7：质量维度级别/否决权单一注册表与统一信号归一。"""

from __future__ import annotations

from core.chapter_quality_gateway import evaluate_chapter_quality
from core.quality_dimension_registry import (
    DimensionLevel,
    audit_dimension_config,
    normalize_l1_signals,
    registered_veto_ids,
)


def test_enhanced_dimensions_default_l1_and_cannot_veto():
    signals = normalize_l1_signals({
        "dialogue_quality": {"passed": False, "issue": "对话重复"},
        "foreshadow_payoff": {"passed": False},
    })
    assert set(signals) == {"dialogue_quality", "foreshadow_payoff"}
    assert registered_veto_ids().isdisjoint(signals)
    decision = evaluate_chapter_quality({
        "score": 65, "passed": False, "issues": ["伏笔超期"],
        "l1_signals": signals, "l0_violations": [],
    }, chapter=1)
    assert decision.passed is True
    assert decision.quality_status == "tolerated"


def test_only_declared_l0_whitelist_can_veto():
    decision = evaluate_chapter_quality({
        "score": 99, "passed": True, "l0_violations": ["not_registered_veto"],
    }, chapter=1)
    assert decision.passed is True, "未声明维度不得仅因写入 l0_violations 而获得否决权"

    allowed = next(iter(registered_veto_ids()))
    blocked = evaluate_chapter_quality({
        "score": 99, "passed": True, "l0_violations": [allowed],
    }, chapter=1)
    assert blocked.passed is False
    assert blocked.quality_status == "failed"


def test_config_cannot_declare_unknown_veto_dimension():
    problems = audit_dimension_config({
        "dimensions": {
            "new_unreviewed_dimension": {"level": "L0", "veto": True},
            "dialogue_quality": {"level": "L1", "veto": False},
        }
    })
    assert any("new_unreviewed_dimension" in item for item in problems)
    assert not audit_dimension_config({"dimensions": {"dialogue_quality": {"level": "L1"}}})


def test_registry_exposes_levels_and_source():
    assert DimensionLevel.L1.value == "L1"
    assert audit_dimension_config(None) == []


def test_targeted_feedback_preserves_location_snippet_and_suggestion():
    from core.chapter_quality_gateway import build_targeted_feedback

    inspection = {
        "score": 55,
        "revision_suggestions": [{
            "target": "dialogue", "position": "第3段",
            "snippet": "“你来了。”", "suggestion": "让对话体现双方立场差异",
        }],
    }
    text = build_targeted_feedback(inspection, 55)
    assert "第3段" in text and "“你来了。”" in text and "立场差异" in text
    assert build_targeted_feedback({"issues": []}, 55) == ""


def test_helper_feedback_uses_same_targeted_details():
    from core.ai_controller_helpers import AIControllerHelperMixin

    helper = object.__new__(AIControllerHelperMixin)
    helper._extract_rewrite_feedback = lambda inspection, score: "主编批语"
    helper._collect_opening_special_feedback = lambda inspection: ""
    text = helper._build_chapter_rewrite_feedback({
        "score": 55,
        "targeted_issues": [{
            "target": "repetition", "position": "第8段",
            "snippet": "他再次握紧拳头", "suggestion": "替换重复动作并推进冲突",
        }],
    })
    assert "第8段" in text and "他再次握紧拳头" in text and "推进冲突" in text
