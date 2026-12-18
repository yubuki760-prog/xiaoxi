"""网关对未核实引用与证据冲突的处置边界。"""
from __future__ import annotations


def test_unverified_writing_citation_cannot_be_tolerated_at_near_line_score():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": True, "score": 71, "overall_score": 71,
        "coverage": 0.92, "score_basis": "partial", "l0_violations": [],
        "evidence_conflict": True, "claims_unverified": False,
        "unverified_findings": [{"kind": "写作要求未满足", "quote": "未定位引文"}],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "正文内容" * 600},
        task_plan={"words_per_chapter": 2500}, chapter=1,
    )
    assert decision.passed is False
    assert decision.disposition.value == "retried"
    assert decision.quality_status == "needs_review"


def test_generic_l1_dimension_names_do_not_tolerate_failed_inspection():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": False, "overall_score": 84, "coverage": 0.90,
        "score_basis": "evaluated", "l0_violations": [],
        "l1_signals": ["emotion_arc", "reader_engagement"],
        "issues": ["调查员未经查证就认定她非法持有，行为缺乏动机"],
        "suggestions": ["补足查证与因果"],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "她接受调查并说明证据来源。" * 80},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "retried"


def test_confirmed_forbidden_claim_cannot_be_tolerated_by_l1_signals():
    from core.chapter_quality_gateway import evaluate_chapter_quality
    from core.forbidden_claim_review import promote_claim_review

    quote = "她感觉视网膜裂开一道缝，看见不属于这个房间的地下室"
    inspection = {
        "passed": False, "overall_score": 84, "coverage": 0.82,
        "score_basis": "evaluated", "l0_violations": [],
        "l1_signals": ["emotion_arc", "reader_engagement"],
        "checks": {"setting_compliance": {
            "confirmed_forbidden_claims": [{
                "forbidden": "突然新增能力", "quote": quote,
            }],
        }},
    }
    promote_claim_review(inspection, inspection["checks"]["setting_compliance"])
    decision = evaluate_chapter_quality(
        inspection, {"content": quote},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "blocked"
    assert decision.quality_status == "failed"
    assert "quality_confirmed_forbidden_claim" in decision.l0_violations


def test_unsupported_semantic_claim_is_not_confirmed_hard_blocker():
    from core.forbidden_claim_review import promote_claim_review

    inspection = {"passed": True, "l0_violations": []}
    promote_claim_review(inspection, {
        "confirmed_forbidden_claims": [],
        "unsupported_semantic_claims": [{"forbidden": "巧合解决案件", "quote": "她打开门"}],
    })
    assert "quality_confirmed_forbidden_claim" not in inspection.get("l0_violations", [])
    assert inspection.get("passed") is True


def test_locatable_unverified_claim_is_review_gate_not_fabricated_blocker():
    from core.chapter_quality_gateway import evaluate_chapter_quality
    from core.forbidden_claim_review import promote_claim_review

    inspection = {
        "passed": False, "overall_score": 77, "coverage": 1.0,
        "score_basis": "evaluated", "issues": ["主角未主动核验编号与授权记录"],
        "suggestions": ["让她核对执法记录并提出反证"], "l0_violations": [],
    }
    promote_claim_review(inspection, {
        "requires_review": True,
        "unverified_forbidden_claims": [{"forbidden": "突然新增能力", "quote": "可定位但不支持指控"}],
        "fabricated_forbidden_claims": [],
    })
    assert inspection["claims_unverified"] is True
    assert inspection["evidence_conflict"] is False
    assert "quality_evidence_unresolved" not in inspection["l0_violations"]
    decision = evaluate_chapter_quality(
        inspection, {"content": "她核对编号并提出反证。" * 60},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "retried"
