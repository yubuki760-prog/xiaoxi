"""评分覆盖率边界：非法权重、未知维度、真实入口与截断 JSON。"""
from __future__ import annotations

from core.quality_scoring_rules import parse_scoring_result
from tests.test_quality_score_coverage import _all_dims, _raw


def test_non_finite_or_negative_weight_invalidates_scoring_instead_of_division_pollution():
    from core.quality_scoring_rules import BASE_DIMENSIONS

    valid = _all_dims(85)
    for bad_weight in (float("nan"), float("inf"), -0.1, "not-a-number"):
        custom = [dict(dim) for dim in BASE_DIMENSIONS]
        custom[0]["weight"] = bad_weight
        result = parse_scoring_result(_raw(valid), dimensions=custom)

        assert result["score_basis"] == "error"
        assert result["overall_score"] is None
        assert result["passed"] is False
        assert result["coverage"] == 0.0
        assert result["score_audit"]["invalid_weights"]


def test_real_inspector_entry_preserves_unknown_dimension_audit():
    from core.quality_inspector import QualityInspector

    raw = _raw({**_all_dims(85), "brand_new_metric": {"score": 40}})
    inspector = object.__new__(QualityInspector)
    result = inspector._parse_ai_quality_response(raw)

    assert any(
        item.get("id") == "brand_new_metric"
        for item in result["unverified"] if isinstance(item, dict)
    )
    assert "brand_new_metric" not in result["dimension_scores"]
    assert result["overall_score"] == 85


def test_unknown_dimensions_are_audited_as_unevaluated_without_weight_or_fake_score():
    raw = _all_dims(85)
    raw["unknown_future_dimension"] = {"score": 100, "comment": "新指标"}
    result = parse_scoring_result(_raw(raw))

    unknown = [item for item in result["unverified"] if item.get("id") == "unknown_future_dimension"]
    assert len(unknown) == 1
    assert unknown[0]["status"] == "not_evaluated"
    assert "unknown_future_dimension" not in result["dimension_scores"]
    assert result["coverage"] == 1.0
    assert result["overall_score"] == 85


def test_truncated_json_with_complete_dimension_object_is_not_accepted_as_valid_report():
    raw = _raw(_all_dims(85))
    truncated = raw[: raw.rfind('"suggestions"')]
    result = parse_scoring_result(truncated)

    assert result["passed"] is False
    assert result["score_basis"] == "error"
    assert result["overall_score"] is None or result["coverage"] < 0.70


def test_tail_truncation_after_complete_dimension_scores_is_not_salvaged_as_full_pass():
    raw = _raw(_all_dims(85))
    marker = '"suggestions"'
    start = raw.index(marker)
    assert raw[:start].rstrip().endswith(',')
    truncated = raw[: start - 1] + "}"

    result = parse_scoring_result(truncated)

    assert result["passed"] is False
    assert result["score_basis"] == "error"
    assert result["overall_score"] is None
    assert result["is_parse_failure"] is True


def test_real_inspector_entry_rejects_truncation_at_every_json_stage():
    from core.quality_inspector import QualityInspector

    raw = _raw(_all_dims(85))
    marker = '"suggestions"'
    positions = {
        len(raw) // 4, len(raw) // 2, 3 * len(raw) // 4,
        raw.index(marker) - 2, len(raw) - 20, len(raw) - 5,
    }
    inspector = object.__new__(QualityInspector)
    for position in sorted(positions):
        result = inspector._parse_ai_quality_response(raw[:position])
        assert result["passed"] is False, position
        assert result["overall_score"] is None, position
        assert result["score_basis"] == "error", position
        assert result["coverage"] == 0.0, position
