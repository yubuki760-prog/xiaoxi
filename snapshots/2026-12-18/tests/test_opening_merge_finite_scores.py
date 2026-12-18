"""开篇规则/AI 合并评分不得把非有限值或布尔值当成有效分。"""

import math

import pytest

from core.quality_opening_check_mixin import QualityOpeningCheckMixin


@pytest.mark.parametrize("raw_ai", [math.nan, math.inf, -math.inf, True])
def test_invalid_ai_score_keeps_valid_rule_result(raw_ai):
    result = QualityOpeningCheckMixin()._merge_opening_check_results(
        {"score": 80, "issue": ""},
        {"overall_score": raw_ai},
    )

    assert result["ai_score"] is None
    assert result["rule_score"] == 80.0
    assert result["score"] == 80
    assert result["coverage"] == 0.5
    assert result["not_evaluated"] is True
    assert result["passed"] is False


def test_invalid_rule_score_does_not_poison_valid_ai_result():
    result = QualityOpeningCheckMixin()._merge_opening_check_results(
        {"score": math.nan},
        {"overall_score": 90},
    )

    assert result["rule_score"] is None
    assert result["ai_score"] == 90.0
    assert result["score"] == 90
    assert result["coverage"] == 0.5


def test_both_invalid_scores_are_unevaluated_not_fake_pass():
    result = QualityOpeningCheckMixin()._merge_opening_check_results(
        {"score": math.inf},
        {"overall_score": math.nan},
    )

    assert result["score"] is None
    assert result["coverage"] == 0.0
    assert result["not_evaluated"] is True
    assert result["passed"] is False
