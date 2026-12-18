"""重写改善判定：覆盖下降与新增 L0 不得被分数上涨掩盖。"""
from __future__ import annotations

from core.chapter_rewrite_convergence import assess_rewrite_round


def _assess(**overrides):
    kwargs = {
        "previous_content": "旧稿内容", "content": "完全不同的新稿内容",
        "previous_inspection": {"coverage": 0.92, "issues": []},
        "inspection": {"coverage": 0.92, "issues": []},
        "previous_hash": "a", "current_hash": "b",
        "previous_l0": set(), "current_l0": set(),
        "score_delta": 8.0, "passed": False,
    }
    kwargs.update(overrides)
    return assess_rewrite_round(**kwargs)


def test_score_increase_with_coverage_drop_is_not_improvement():
    convergence, improved = _assess(inspection={"coverage": 0.40, "issues": []})
    assert improved is False
    assert convergence["coverage_drop"] >= 0.40


def test_large_drop_but_still_above_minimum_is_not_coverage_regression():
    convergence, _improved = _assess(inspection={"coverage": 0.78, "issues": []})
    assert convergence["coverage_regressed"] is False
    assert convergence["coverage_drop"] == 0.14


def test_drop_below_minimum_still_regresses():
    convergence, _improved = _assess(inspection={"coverage": 0.64, "issues": []})
    assert convergence["coverage_regressed"] is True


def test_new_l0_hard_violation_is_not_improvement_even_with_higher_score():
    convergence, improved = _assess(current_l0={"l0_pov_confusion"})
    assert improved is False
    assert convergence["new_l0_violations"] == ["l0_pov_confusion"]


def test_score_increase_with_stable_coverage_and_no_new_l0_can_improve():
    _convergence, improved = _assess()
    assert improved is True


def test_run012_high_similarity_same_issue_score_jump_is_not_improvement():
    from core.chapter_quality_gateway_rewrite import stop_reason

    before = "沈砚秋把存储卡放进抽屉，门外的脚步声停了。" * 12
    after = before + "她没有开门。"
    issue = "第3章提前揭示显影液代价的本质，缺少未来事件证据"
    convergence, improved = _assess(
        previous_content=before,
        content=after,
        previous_inspection={"coverage": 0.92, "issues": [issue]},
        inspection={"coverage": 0.92, "issues": [issue]},
        score_delta=6.0,
    )

    assert convergence["content_similarity"] >= 0.97
    assert convergence["persistent_issues"] == [issue]
    assert convergence["near_duplicate_unresolved"] is True
    assert convergence["score_only_improvement"] is True
    assert improved is False
    assert stop_reason(False, 0, convergence) == "near_duplicate_without_pass"


def test_coverage_regression_or_low_coverage_stops_immediately():
    from core.chapter_quality_gateway_rewrite import stop_reason

    base = {"content_similarity": 0.5, "coverage_regressed": False}
    assert stop_reason(False, 0, {**base, "coverage_regressed": True}) == "coverage_regressed"
    assert stop_reason(False, 0, {
        **base, "coverage_after": 0.56,
    }) == "evaluation_coverage_below_0.70"
