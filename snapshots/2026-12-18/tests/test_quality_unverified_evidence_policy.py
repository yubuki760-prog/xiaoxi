"""无引文题材意见与传说概述不得误升级为硬阻断；原样外移。"""
from __future__ import annotations


def test_genre_opinion_without_quote_does_not_set_top_level_unverified():
    from core.quality_claim_evidence import apply_claim_evidence_to_inspection

    inspection = {"passed": False, "issues": ["主角未主动查证"], "l0_violations": []}
    apply_claim_evidence_to_inspection({"genre": {
        "evaluation_status": "claims_unverified",
        "unverified_findings": [{
            "check": "genre", "issue": "直接罗列近未来科技设定", "quote": "",
            "reason": "genre_guidance_claim_without_locatable_quote",
        }],
    }}, inspection, "她主动核对了编号。")
    assert inspection["claims_unverified"] is not True
    assert inspection["unverified_findings"]


def test_lore_without_quote_keeps_review_gate_but_allows_actionable_rewrite():
    from types import SimpleNamespace

    from core.chapter_quality_gateway import ChapterQualityGateway, evaluate_chapter_quality
    from core.chapter_quality_gateway_rewrite import has_unclosed_evidence
    from core.lore_revelation_evidence import apply_lore_evidence_to_inspection

    inspection = {
        "passed": False, "overall_score": 80, "coverage": 1.0,
        "score_basis": "evaluated", "l0_violations": [],
        "issues": ["主角被动接受系统生成的真相，未进行主动查证或反驳"],
        "suggestions": ["让她核对证据并采取可验证行动"],
    }
    apply_lore_evidence_to_inspection({"lore_revelation": {
        "claims_unverified": True,
        "premature_revelation_evidence": [{
            "status": "unverified", "claim": "后期记忆代价机制",
            "quote": "", "has_quote": False, "reason": "缺少可定位正文引文",
        }],
    }}, inspection)
    assert inspection["claims_unverified"] is True
    assert "quality_evidence_unresolved" not in inspection["l0_violations"]
    gateway = SimpleNamespace(
        _has_actionable_quality_feedback=ChapterQualityGateway._has_actionable_quality_feedback,
    )
    assert has_unclosed_evidence(gateway, inspection) is False
    decision = evaluate_chapter_quality(
        inspection, {"content": "她核对编号并反驳指控。" * 60},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "retried"
    assert decision.quality_status == "needs_review"
    assert "quality_evidence_unresolved" not in decision.l0_violations


def test_unknown_legacy_unresolved_source_remains_hard_blocked():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": False, "overall_score": 80, "coverage": 1.0,
        "score_basis": "evaluated", "claims_unverified": True,
        "l0_violations": ["quality_evidence_unresolved"],
        "issues": ["存在需要核实的问题"],
        "unverified_findings": [{"kind": "unknown_external_audit", "reason": ""}],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "她核对编号并主动反驳。" * 60},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "blocked"
    assert "quality_evidence_unresolved" in decision.l0_violations


def test_legacy_soft_lore_l0_is_reclassified_on_reevaluation():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": False, "overall_score": 80, "coverage": 1.0,
        "score_basis": "evaluated", "claims_unverified": True,
        "evidence_conflict": False,
        "l0_violations": ["quality_evidence_unresolved"],
        "issues": ["主角未主动查证，完全依赖投影仪展示的影像"],
        "unverified_findings": [{
            "kind": "premature_revelation_unverified",
            "reason": "缺少可定位正文引文", "has_quote": False,
            "quote": "一段并不能支持指控的概述",
        }],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "她核对编号并主动反驳。" * 60},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "retried"
    assert "quality_evidence_unresolved" not in decision.l0_violations
