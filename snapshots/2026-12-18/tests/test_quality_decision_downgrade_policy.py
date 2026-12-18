"""保守降级语义边界：unverifiable / 非良性未评估 → needs_review；良性默认与缺配置目标不误伤。

从 tests/test_quality_decision_evidence.py 按职责拆出（文件体积红线对账）。
"""
from __future__ import annotations


def test_partial_coverage_with_unverifiable_checks_is_needs_review_not_accepted():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": True, "score": 75, "overall_score": 75,
        "coverage": 0.76, "score_basis": "partial", "l0_violations": [],
        "unverifiable_checks": ["genre", "opening_quality"],
        "not_evaluated": [
            {"check": "genre", "reason": "检查未完成"},
            {"check": "conflict_arc", "reason": "no_project_history"},
        ],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "正文内容" * 600},
        task_plan={"words_per_chapter": 2500}, chapter=3,
    )
    assert decision.passed is False
    assert decision.quality_status == "needs_review"


def test_failed_evaluation_status_without_history_reason_is_needs_review():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": True, "score": 80, "overall_score": 80,
        "coverage": 0.84, "score_basis": "partial", "l0_violations": [],
        "not_evaluated": [{"check": "genre", "reason": "检查未完成"}],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "正文内容" * 600},
        task_plan={"words_per_chapter": 2500}, chapter=3,
    )
    assert decision.passed is False
    assert decision.quality_status == "needs_review"


def test_target_unavailable_mechanical_rows_alone_still_allows_acceptance():
    """机械检查缺配置目标（未提供 words_per_chapter）是评估上下文限制，不应保守降级。

    对应 book_run e2e 契约：干净 80 分正文章必须能转正式；行仍留在 not_evaluated
    供“篇幅未裁决，不代表已合格”声明核对。
    """
    from core.chapter_quality_gateway import evaluate_chapter_quality

    row = {
        "check": "chapter_length",
        "status": "target_unavailable",
        "reason": "未提供 words_per_chapter 或可读 project_plan.json；篇幅未裁决，不代表已合格。",
    }
    inspection = {
        "passed": True, "score": 80, "overall_score": 80,
        "l0_violations": [],
        "not_evaluated": [row, dict(row)],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "正文内容" * 600},
        task_plan={}, chapter=1,
    )
    assert decision.passed is True
    assert decision.quality_status != "needs_review"


def test_benign_no_history_unevaluated_alone_still_allows_acceptance():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": True, "score": 82, "overall_score": 82,
        "coverage": 0.92, "score_basis": "partial", "l0_violations": [],
        "not_evaluated": [{"check": "conflict_arc", "reason": "no_project_history"}],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "正文内容" * 600},
        task_plan={"words_per_chapter": 2500}, chapter=3,
    )
    assert decision.passed is True


def test_full_evaluation_passing_remains_accepted():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": True, "score": 82, "overall_score": 82,
        "coverage": 1.0, "score_basis": "evaluated", "l0_violations": [],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "正文内容" * 600},
        task_plan={"words_per_chapter": 2500}, chapter=3,
    )
    assert decision.passed is True
