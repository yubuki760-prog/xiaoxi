"""无正文引文的设定指控保留待复核，但不生成伪具体改写约束。"""
from __future__ import annotations


def test_lore_claim_without_quote_keeps_review_flag_but_not_rewrite_constraint():
    from core.lore_revelation_evidence import apply_lore_evidence_to_inspection

    inspection = {}
    apply_lore_evidence_to_inspection({"lore_revelation": {
        "claims_unverified": True,
        "premature_revelation_evidence": [{
            "status": "unverified", "claim": "后期记忆代价机制",
            "quote": "无法定位的概述", "has_quote": False,
            "reason": "缺少可定位正文引文",
        }],
    }}, inspection)
    assert inspection["claims_unverified"] is True
    assert inspection["unverified_lore_revelations"]
    assert inspection.get("revision_constraints") == []
