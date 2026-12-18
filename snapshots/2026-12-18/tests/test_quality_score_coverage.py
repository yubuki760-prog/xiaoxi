"""质量评分覆盖率与真实性契约（AC-1/AC-2）。"""
from __future__ import annotations

import json

from core.quality_scoring_rules import BASE_DIMENSIONS, parse_scoring_result


def _raw(dim_scores: dict | None = None, **extra) -> str:
    payload: dict[str, object] = {"score": 80, "passed": True, "issues": [], "suggestions": []}
    if dim_scores is not None:
        payload["dimension_scores"] = dim_scores
    payload.update(extra)
    return json.dumps(payload, ensure_ascii=False)


def _weight(dim: dict) -> float:
    return float(dim.get("weight", dim["base_weight"]))


def _all_dims(score: int = 85) -> dict:
    return {dim["id"]: {"score": score, "deductions": [], "bonuses": []} for dim in BASE_DIMENSIONS}


def _assert_not_evaluated(result: dict, dim_id: str) -> None:
    detail = result["dimension_scores"][dim_id]
    assert detail["score"] is None
    assert detail["status"] == "not_evaluated"


def _assert_remaining_not_evaluated(result: dict) -> None:
    for dim in BASE_DIMENSIONS[3:]:
        _assert_not_evaluated(result, str(dim["id"]))


def test_missing_dimensions_not_default_80_and_coverage_normalizes():
    selected = BASE_DIMENSIONS[:3]
    raw = {dim["id"]: {"score": value} for dim, value in zip(selected, (90, 80, 70), strict=True)}
    result = parse_scoring_result(_raw(raw))

    expected_coverage = round(sum(_weight(dim) for dim in selected), 4)
    assert result["coverage"] == expected_coverage
    assert result["evaluated_weight"] > 0
    assert len(result["unverified"]) == len(BASE_DIMENSIONS) - 3
    _assert_remaining_not_evaluated(result)
    # 90*.15 + 80*.15 + 70*.12 = 33.9 / .42 = 80.71 -> 80
    assert result["overall_score"] == 80
    assert result["score_basis"] == "partial"
    assert result["passed"] is False, "覆盖率低于 0.70 不得自动通过"
    assert result["quality_status"] in {"partial", "needs_review"}


def test_all_missing_is_unverified_not_fake_zero_or_80():
    result = parse_scoring_result(_raw({}))

    assert result["coverage"] == 0.0
    assert result["score_basis"] == "unverified"
    assert result["overall_score"] is None
    assert result["passed"] is False
    assert result["quality_status"] == "unverified"
    assert len(result["unverified"]) == len(BASE_DIMENSIONS)


def test_invalid_score_and_explicit_error_are_unverified():
    raw = {
        "character_consistency": {"score": "not-a-number"},
        "plot_pacing_and_structure": {"score": 88, "status": "error", "error": "timeout"},
        "prose_and_immersion": {"score": 70},
    }
    result = parse_scoring_result(_raw(raw))

    assert result["dimension_scores"]["character_consistency"]["status"] == "not_evaluated"
    assert result["dimension_scores"]["plot_pacing_and_structure"]["status"] == "error"
    assert result["dimension_scores"]["prose_and_immersion"]["score"] == 70
    assert result["coverage"] > 0
    assert result["score_basis"] == "partial"


def test_full_coverage_can_pass_and_keeps_score_audit():
    result = parse_scoring_result(_raw(_all_dims(85)))

    assert result["coverage"] == 1.0
    assert result["score_basis"] == "evaluated"
    assert result["overall_score"] == 85
    assert result["passed"] is True
    assert result["quality_status"] == "passed"
    assert result["score_audit"]["raw_base_score"] == 85


def test_l0_blocks_even_with_full_coverage():
    result = parse_scoring_result(_raw(
        _all_dims(95),
        l0_violations=["l0_pov_confusion"],
    ))

    assert result["coverage"] == 1.0
    assert result["passed"] is False


def test_placeholder_80_with_unevaluated_comment_not_counted():
    raw = _all_dims(90)
    raw["worldbuilding_and_lore"] = {"score": 80, "comment": "未评估"}
    raw["commercial_hooks"] = {"score": 80, "comment": "无法评估：缺少读者信号"}
    result = parse_scoring_result(_raw(raw))

    assert result["dimension_scores"]["worldbuilding_and_lore"]["status"] == "not_evaluated"
    assert result["dimension_scores"]["worldbuilding_and_lore"]["score"] is None
    assert result["dimension_scores"]["commercial_hooks"]["status"] == "not_evaluated"
    assert result["coverage"] < 1.0
    assert len(result["unverified"]) == 2


def test_legacy_parse_failure_remains_conservative():
    result = parse_scoring_result("not json at all")

    assert result["is_parse_failure"] is True
    assert result["passed"] is False
    assert result["score_basis"] in {"error", "unverified"}


def test_legacy_chapter_pass_is_kept_but_coverage_is_explicitly_unverified():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    decision = evaluate_chapter_quality({
        "score": 82, "passed": True, "quality_status": "passed", "issues": [],
    }, task_plan={})

    assert decision.passed is True
    assert decision.coverage is None
    assert decision.score is not None
    assert decision.quality_status == "passed"
    assert decision.mechanical_issues == []
    assert any(
        item.get("id") == "legacy_coverage_unverified"
        for item in decision.unverified
        if isinstance(item, dict)
    )
    from core.chapter_application_service import ChapterApplicationService

    persisted = ChapterApplicationService.quality_values(
        {"score": 82, "passed": True, "issues": []}, decision.passed, decision.score,
    )
    assert any(item.get("id") == "legacy_coverage_unverified" for item in persisted["unverified"])


def test_opening_quality_outside_opening_chapters_is_not_missing_weight():
    from core.quality_check_envelope_support import collect_check_scores
    from core.quality_opening_check_mixin import opening_quality_applicable

    plan = {"total_chapters": 8, "genre": "近未来都市悬疑"}
    assert opening_quality_applicable(2, plan) is True
    assert opening_quality_applicable(3, plan) is False
    inspection = {
        "chapter": 3, "task_plan": plan, "scores": {"genre": 85},
        "checks": {"genre": {"score": 85}},
        "not_applicable_checks": ["character", "power_level", "growth"],
    }
    state = collect_check_scores(inspection)
    assert "opening_quality" not in {item.get("check") for item in state.unverified}
    assert state.total_weight == 0.74


def test_opening_quality_missing_inside_opening_chapters_still_blocks_coverage():
    from core.quality_check_envelope_support import collect_check_scores
    from core.quality_opening_check_mixin import opening_quality_applicable

    plan = {"total_chapters": 8, "genre": "近未来都市悬疑"}
    assert opening_quality_applicable(2, plan) is True
    inspection = {
        "chapter": 2, "task_plan": plan, "scores": {},
        "not_applicable_checks": ["character", "power_level", "growth"],
    }
    state = collect_check_scores(inspection)
    assert "opening_quality" in {item.get("check") for item in state.unverified}
    assert state.total_weight == 0.80
