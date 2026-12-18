"""失败候选必须保留 blocked 的证据原因，不能只留分数和 issues。"""
from __future__ import annotations

import json
from pathlib import Path

from core.chapter_generation_commit import preserve_rejected_candidate


def test_rejected_candidate_persists_l0_and_unverified_details(tmp_path):
    class Decision:
        quality_status = "needs_review"
        score = 62

    inspection = {
        "issues": ["证据未决"],
        "l0_violations": ["quality_evidence_unresolved"],
        "evidence_conflict": True,
        "claims_unverified": True,
        "unverified_findings": [{"kind": "禁令", "reason": "引文未定位", "quote": "不存在"}],
        "not_evaluated": [{"check": "comprehensive", "reason": "timeout"}],
        "required_unevaluated_checks": [],
    }
    md_path = Path(preserve_rejected_candidate(str(tmp_path), 1, "真实正文", inspection, Decision()))
    assert md_path
    payload = json.loads(md_path.with_suffix(".json").read_text(encoding="utf-8"))
    assert payload["l0_violations"] == ["quality_evidence_unresolved"]
    assert payload["evidence_conflict"] is True
    assert payload["unverified_findings"][0]["quote"] == "不存在"
    assert payload["not_evaluated"][0]["check"] == "comprehensive"
