"""传说证据合并、异常历史值与权威上下文回归；由原文件原样外移。"""
from __future__ import annotations

from tests.test_lore_revelation_evidence import _Host


def test_duplicate_revelation_rows_merge_by_finding_and_quote():
    from core.lore_revelation_evidence import _merge_unverified_findings

    inspection = {"unverified_findings": [
        {"kind": "premature_revelation_unverified", "finding": "同一指控", "quote": "同一句",
         "status": "unverified", "reason": "第一次"},
    ]}
    _merge_unverified_findings(inspection, [
        {"finding": "同一指控", "quote": "同一句", "status": "unverified",
         "reason": "第二次", "planned_source": "extra"},
    ])
    rows = [
        item for item in inspection["unverified_findings"]
        if item.get("finding") == "同一指控"
    ]
    assert len(rows) == 1


def test_non_list_existing_collections_do_not_block_unverified_status():
    from core.lore_revelation_evidence import apply_lore_evidence_to_inspection

    for field in ("unverified_findings", "issues"):
        inspection = {"passed": True, field: "历史损坏值"}
        ai_results = {"lore_revelation": {
            "claims_unverified": True,
            "premature_revelation_evidence": [{"status": "unverified", "finding": "缺少引文"}],
        }}

        apply_lore_evidence_to_inspection(ai_results, inspection)

        assert inspection["passed"] is False
        assert inspection["quality_status_override"] == "needs_review"
        assert inspection["claims_unverified"] is True
        assert inspection[field] == "历史损坏值"


def test_nested_power_system_and_reveal_boundary_reach_quality_context(tmp_path):
    import json

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "power_system": {"early": "触觉共情读取残留记忆，深度使用会导致幻觉"},
        "writing_constraints": {"semantic_setting_rules": {
            "deep_settings_reveal_boundary": ["算法熵增税阈值不得在第一章完全揭露"],
        }},
    }), encoding="utf-8")
    context = _Host._setting_authorized_context({"project_dir": str(tmp_path)})
    assert "触觉共情" in context
    assert "不得在第一章完全揭露" in context
