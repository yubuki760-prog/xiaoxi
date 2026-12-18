"""core/chapter_quality_decision.py（裁决管线拆分模块）直接断言：分数解析、阈值回落、裁决入口。"""
from __future__ import annotations


def test_quality_score_rejects_bool_and_unverified_basis():
    from core.chapter_quality_decision import _quality_score

    assert _quality_score({"score": True}, {}) is None
    assert _quality_score({"score_basis": "unverified"}, {}) is None
    assert _quality_score({"score": "82"}, {}) == 82.0


def test_retry_threshold_falls_back_to_default_on_bad_rules():
    from core.chapter_quality_decision import _retry_threshold

    assert _retry_threshold({"quality_rules": {"retry_threshold": "65"}}, None) == 65.0
    assert _retry_threshold({"quality_rules": {"retry_threshold": "bad"}}, None) == 70.0
    assert _retry_threshold({}, 60) == 60.0


def test_evaluate_chapter_quality_decision_contract_via_split_module():
    from core.chapter_quality_decision import evaluate_chapter_quality

    decision = evaluate_chapter_quality(
        {"passed": True, "score": 82, "overall_score": 82, "coverage": 1.0,
         "score_basis": "evaluated", "l0_violations": []},
        {"content": "正文内容" * 600},
        task_plan={"words_per_chapter": 2500}, chapter=3,
    )
    assert decision.passed is True
    as_dict = decision.as_dict()
    assert as_dict["quality_passed"] is True
    assert as_dict["disposition"] == "passed"
