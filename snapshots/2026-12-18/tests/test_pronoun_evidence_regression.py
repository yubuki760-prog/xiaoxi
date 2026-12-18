"""真实 run_013：代词伪证不得扣分、双扣或在评分后丢失待复核证据。"""
from __future__ import annotations

import json


def _payload() -> dict:
    return {
        "overall_score": 82, "passed": True,
        "dimension_scores": {"character_consistency": {"score": 70, "deductions": [{
            "reason": "代词错乱严重，破坏主角形象统一性",
            "quote": "沈砚秋扣住桌沿。她知道这些人是谁……", "points": -30,
        }]}},
        "red_lines_violations": [],
        "reader_experience": {"reader_complaints": ["代词一会儿她一会儿他，很出戏"]},
    }


def test_pronoun_quote_without_wrong_pronoun_cannot_penalize_or_double_charge():
    from core.quality_inspector import QualityInspector

    payload = _payload()
    quote = "沈砚秋低声自语。她没有急着更换零件……沈砚秋扣住桌沿。她知道这些人是谁……"
    payload["red_lines_violations"] = [{
        "rule_id": "pronoun_schizophrenia", "character": "沈砚秋",
        "issue": "代词混用，后文突然变为他", "quote": quote, "penalty": -30,
    }]
    payload["setting_compliance"] = {"user_rejection_violations": [{
        "rejected_content": "代词混用（红线）", "quote": quote, "penalty": -30,
    }]}
    result = QualityInspector()._parse_ai_quality_response(
        json.dumps(payload, ensure_ascii=False),
        chapter_content="沈砚秋低声自语。她没有急着更换零件。沈砚秋扣住桌沿。她知道这些人是谁。",
    )
    assert result["score_audit"]["red_line_penalty"] == 0
    assert result["score_audit"]["setting_compliance_penalty"] == 0
    assert result["dimension_scores"]["character_consistency"]["score"] == 100
    assert result["dimension_scores"]["character_consistency"]["deductions"] == []
    assert not any("代词" in str(issue) for issue in result.get("issues", []))
    assert any("代词" in str(item) for item in result.get("refuted_findings", []))


def test_slash_pronoun_template_is_not_evidence_of_actual_mix():
    from core.quality_claim_semantics import _pronoun_evidence_invalid
    from core.quality_inspector import QualityInspector

    record = {
        "rule_id": "pronoun_schizophrenia", "character": "沈砚秋",
        "issue": "代词混用：前文称她，后文突然变为他", "quote": "他/她",
    }
    assert _pronoun_evidence_invalid(record, "红线", "他/她") is True
    assert _pronoun_evidence_invalid(record, "红线", "她/他") is True

    payload = _payload()
    payload["red_lines_violations"] = [{**record, "penalty": -30}]
    result = QualityInspector()._parse_ai_quality_response(
        json.dumps(payload, ensure_ascii=False), chapter_content="她站在实验台前。",
    )
    assert result["score_audit"]["red_line_penalty"] == 0
    assert result.get("unverified_findings") == []


def test_model_issue_containing_explicit_no_problem_review_is_refuted():
    from core.quality_inspector import QualityInspector

    payload = _payload()
    payload["red_lines_violations"] = [{
        "rule_id": "pronoun_schizophrenia", "character": "沈砚秋",
        "issue": "检查：全文对沈砚秋统一使用‘她’，似乎没有明显的‘他/她’混用；"
                 "文中‘他’指委托人。等等，再检查一遍，仍然没有问题。",
        "quote": "沈砚秋打断了他。她拔掉数据线。", "penalty": -30,
    }]
    result = QualityInspector()._parse_ai_quality_response(
        json.dumps(payload, ensure_ascii=False),
        chapter_content="沈砚秋打断了他。她拔掉数据线。",
    )
    assert result["score_audit"]["red_line_penalty"] == 0
    assert any("代词" in str(item) for item in result.get("refuted_findings", []))


def test_other_male_client_object_is_not_protagonist_pronoun_drift():
    from core.opening_fact_checks import opening_identity_findings

    content = "沈砚秋没有理会他的恐惧，也没有多问。她接过人偶残肢，固定在夹具上。"
    assert opening_identity_findings(
        content, {"main_character": "沈砚秋", "main_character_pronoun": "她"},
    ) == []


def test_first_ability_display_without_authoritative_rule_is_advisory():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "她滴下静默显影液，神经接口浮现数据流，随后头痛欲裂。"
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": content}],
    }
    audited = audit_setting_compliance_result(
        result, content, {"world_type": "旧物修复与异常感知；神经接口读取残留数据"},
    )
    assert audited["passed"] is True
    assert audited["score"] == 50
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["creative_advisories"]


def test_nested_setting_ledger_card_authorizes_item_first_display():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = (
        "她滴下静默显影液，蚀痕浮现出被删除的日志。试剂随即腐蚀她的指尖，"
        "死者的恐惧记忆令她头痛欲裂。"
    )
    task_plan = {
        "world_type": "近未来都市，旧物修复与异常感知并存",
        "power_system": {"early": "建立主角初始目标和能力边界"},
        "setting_ledger": {"setting_cards": [{
            "name": "静默显影液（The Silent Developer）",
            "summary": "能迫使物品吐露被抹去的真实历史，但会引发剧烈排斥反应",
            "detail": {
                "traits": ["涂抹后浮现伪造痕迹与原始日志"],
                "costs": ["腐蚀皮肤", "体验死者恐惧记忆，精神负荷剧增"],
                "limitations": ["只对残留物理痕迹的旧物有效"],
            },
        }]},
    }
    result = {
        "passed": False, "score": 50, "score_before_forbidden_penalty": 85,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": content}],
    }
    audited = audit_setting_compliance_result(result, content, task_plan)
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unsupported_semantic_claims"]
    assert audited["score"] == 85


def test_project_plan_loader_reads_nested_setting_cards(tmp_path):
    from core.lore_revelation_evidence import load_project_plan_context

    plan = {
        "power_system": {"early": "建立能力边界"},
        "setting_ledger": {"setting_cards": [{
            "name": "静默显影液",
            "detail": {"costs": ["腐蚀使用者皮肤"], "traits": ["浮现被删除日志"]},
        }]},
    }
    (tmp_path / "project_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8",
    )
    context = load_project_plan_context(tmp_path)
    assert context["status"] == "available"
    assert any("静默显影液" in text and "腐蚀" in text
               for text in context["authorized_abilities"])


def test_unauthorized_new_ability_with_quote_still_rejected():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "她展开飞行翅膀，瞬间飞过城市。"
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": content}],
    }
    audited = audit_setting_compliance_result(result, content, {"world_type": "都市修复师"})
    assert audited["passed"] is False
    assert len(audited["confirmed_forbidden_claims"]) == 1


def test_comprehensive_ability_first_display_does_not_penalize():
    from core.quality_inspector import QualityInspector

    content = "她滴下静默显影液，神经接口浮现数据流，随后头痛欲裂。"
    payload = _payload()
    payload["setting_compliance"] = {"user_rejection_violations": [{
        "rejected_content": "突然新增能力", "quote": content, "penalty": -30,
    }]}
    result = QualityInspector()._parse_ai_quality_response(
        json.dumps(payload, ensure_ascii=False), chapter_content=content,
        task_plan={"world_type": "旧物修复与异常感知；神经接口读取残留数据"},
    )
    assert result["score_audit"]["setting_compliance_penalty"] == 0


def test_general_writing_advice_cannot_be_charged_as_empty_user_rejection():
    from core.quality_inspector import QualityInspector

    content = "她把试剂滴在接口上，随后解释了一段设定。"
    payload = _payload()
    payload["setting_compliance"] = {"user_rejection_violations": [{
        "rejected_content": "设定倾倒（Info-dumping）",
        "quote": content, "penalty": -10,
    }]}
    task_plan = {
        "setting_ledger": {"user_rejections": [], "forbidden_settings": ["反派长篇解释"]},
    }
    result = QualityInspector()._parse_ai_quality_response(
        json.dumps(payload, ensure_ascii=False), chapter_content=content,
        task_plan=task_plan,
    )
    assert result["score_audit"]["setting_compliance_penalty"] == 0
    assert any(item.get("kind") == "用户拒绝项" for item in result["refuted_findings"])


def test_system_forbidden_setting_still_charged_with_empty_user_rejections():
    from core.quality_inspector import QualityInspector

    content = "反派开始长篇解释自己的计划。"
    payload = _payload()
    payload["setting_compliance"] = {"user_rejection_violations": [{
        "rejected_content": "反派长篇解释", "quote": content, "penalty": -10,
    }]}
    task_plan = {
        "setting_ledger": {"user_rejections": [], "forbidden_settings": ["反派长篇解释"]},
    }
    result = QualityInspector()._parse_ai_quality_response(
        json.dumps(payload, ensure_ascii=False), chapter_content=content,
        task_plan=task_plan,
    )
    assert result["score_audit"]["setting_compliance_penalty"] == -10


def test_forbidden_review_survives_comprehensive_envelope_reset():
    from core.quality_check_envelope import apply_comprehensive_envelope

    inspection = {
        "passed": False, "issues": [], "l0_violations": [],
        "checks": {"setting_compliance": {
            "requires_review": True,
            "unverified_forbidden_claims": [{"forbidden": "突然新增能力", "quote": ""}],
        }},
        "comprehensive_analysis": {
            "overall_score": 80, "passed": True, "dimension_scores": {},
        },
    }
    apply_comprehensive_envelope(inspection)
    assert inspection["claims_unverified"] is True
    assert inspection["passed"] is False
    assert inspection["unverified_findings"]
    assert "quality_evidence_unresolved" in inspection["l0_violations"]
