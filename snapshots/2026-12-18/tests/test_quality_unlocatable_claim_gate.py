"""未定位指控与证据冲突不得被高分或豁免吞掉"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from core.legacy_compatibility_upgrader import LegacyCompatibilityUpgrader


def test_unlocatable_claim_without_actionable_issue_still_stops_blind_rewrite():
    from core.chapter_quality_gateway import evaluate_chapter_quality
    from core.forbidden_claim_review import promote_claim_review

    inspection = {
        "passed": False, "overall_score": 77, "coverage": 1.0,
        "score_basis": "evaluated", "issues": [], "suggestions": [],
        "l0_violations": [], "dimension_scores": {},
    }
    promote_claim_review(inspection, {
        "requires_review": True,
        "unverified_forbidden_claims": [{"forbidden": "突然新增能力", "quote": ""}],
        "fabricated_forbidden_claims": [],
    })
    assert inspection["evidence_conflict"] is True
    assert "quality_evidence_unresolved" in inspection["l0_violations"]
    decision = evaluate_chapter_quality(
        inspection, {"content": "她核对编号并提出反证。" * 60},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "blocked"


def test_evidence_conflict_cannot_be_tolerated_by_l1_or_exemption():
    from core.chapter_quality_gateway import evaluate_chapter_quality
    from core.quality_claim_evidence import apply_claim_evidence_to_inspection

    inspection = {"passed": True, "issues": [], "l1_signals": [{"id": "minor"}],
                  "exemption_tag": "anti_cliche"}
    ai_results = {"setting_compliance": {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "新增能力", "quote": "他发射激光"}],
    }}
    apply_claim_evidence_to_inspection(ai_results, inspection, "她修好收音机。")
    decision = evaluate_chapter_quality(
        inspection, {"content": "她修好收音机并出门。"},
        task_plan={"words_per_chapter": 0}, chapter=1,
    )
    assert decision.passed is False
    assert decision.disposition.value == "blocked"
    assert "quality_evidence_unresolved" in decision.l0_violations
