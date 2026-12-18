"""AI 禁令指控必须可定位；无证据判断不能充当硬事实或驱动重写。"""
from __future__ import annotations


def test_unquoted_forbidden_claim_is_unverified_not_l0_veto():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "沈砚秋修好录音机，听见求救声。她调大音量，决定去调查。"
    result = {
        "passed": False,
        "score": 85,
        "issue": "违反禁令: 突然新增能力",
        "violated_forbidden": ["突然新增能力", "沿用已有小说人物或案件"],
    }
    audited = audit_setting_compliance_result(result, content)
    assert audited["passed"] is True
    assert audited["score"] == 85
    assert audited["violated_forbidden"] == []
    assert len(audited["unverified_forbidden_claims"]) == 2
    assert audited["requires_review"] is True


def test_quoted_forbidden_evidence_found_in_chapter_remains_rejected():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "她展开飞行翅膀，瞬间飞过城市。"
    result = {
        "passed": False,
        "score": 85,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": "展开飞行翅膀"}],
    }
    audited = audit_setting_compliance_result(result, content)
    assert audited["passed"] is False
    assert audited["score"] <= 50
    assert audited["confirmed_forbidden_claims"]


def test_fabricated_quote_is_quarantined_and_kept_for_audit():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "沈砚秋放下工具，她听见雨声。"
    result = {
        "passed": False,
        "score": 85,
        "issue": "违反禁令: 突然新增能力",
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": "他发射了激光"}],
    }
    audited = audit_setting_compliance_result(result, content)
    assert audited["passed"] is True
    assert audited["score"] == 85
    assert audited["fabricated_forbidden_claims"]
    assert audited["raw_violated_forbidden"]


def test_unverified_claim_stops_blind_rewrite_through_existing_protocol():
    from core.quality_claim_evidence import apply_claim_evidence_to_inspection

    inspection = {"passed": True, "issues": []}
    ai_results = {"setting_compliance": {
        "passed": False, "score": 85, "issue": "违反禁令",
        "violated_forbidden": ["突然新增能力"],
    }}
    apply_claim_evidence_to_inspection(
        ai_results, inspection, "她修好收音机并听见求救声。",
    )
    assert inspection["evidence_conflict"] is True
    assert inspection["claims_unverified"] is True
    assert inspection["passed"] is False
    assert ai_results["setting_compliance"]["passed"] is True


def test_upstream_penalty_is_reversed_when_claim_is_unverified():
    from core.quality_claim_evidence import audit_setting_compliance_result

    result = {"passed": False, "score": 50, "issue": "违反禁令",
              "violated_forbidden": ["突然新增能力"]}
    audited = audit_setting_compliance_result(result, "她修好收音机。")
    assert audited["score"] == 50  # 输入本身已是50时无法反推原分；另测85保留
    assert audited["passed"] is True
    original = {"passed": False, "score": 85, "violated_forbidden": ["突然新增能力"]}
    assert audit_setting_compliance_result(original, "她修好收音机。")["score"] == 85


def test_claim_evidence_promotion_is_idempotent_and_survives_envelope_reset():
    from core.quality_check_envelope import apply_comprehensive_envelope
    from core.quality_claim_evidence import apply_claim_evidence_to_inspection

    ai_results = {"setting_compliance": {
        "score": 80, "violated_forbidden": ["突然新增能力"],
    }}
    inspection = {"passed": True, "issues": [], "l0_violations": []}
    apply_claim_evidence_to_inspection(ai_results, inspection, "她继续修复旧物。")
    apply_comprehensive_envelope(inspection)
    apply_claim_evidence_to_inspection(ai_results, inspection, "她继续修复旧物。")
    assert inspection["evidence_conflict"] is True
    assert inspection["claims_unverified"] is True
    assert inspection["passed"] is False
    assert inspection["l0_violations"].count("quality_evidence_unresolved") == 1
    assert len(inspection["unverified_findings"]) == 1
    assert inspection["issues"].count(
        "禁令指控缺少可定位原文或引文失实；不得作为已确认违规自动改写，保留候选待复核"
    ) == 1


def test_punctuation_only_quote_is_not_confirmed():
    from core.quality_claim_evidence import audit_setting_compliance_result

    result = {"passed": False, "score": 50,
              "violated_forbidden": [{"forbidden": "新增能力", "quote": "。。。"}]}
    audited = audit_setting_compliance_result(result, "她修好收音机。")
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["passed"] is True


def test_genre_claim_without_quote_is_unverified_not_confirmed_issue():
    from core.quality_genre_evidence import filter_genre_guidance_claims

    result = {
        "passed": False, "score": 45,
        "issue": "直接罗列近未来科技设定：文中明确出现了‘静默显影液’及其功效",
        "suggestion": "改为侧面描写",
        "ai_analysis": {"issues": ["直接罗列近未来科技设定"], "suggestions": ["改为侧面描写"]},
    }
    filtered = filter_genre_guidance_claims(result, "她使用静默显影液观察戒指。")
    assert filtered["passed"] is False
    assert filtered["issue"] == ""
    assert filtered["evaluation_status"] == "claims_unverified"
    assert filtered["unverified_findings"]
    assert filtered["ai_analysis"]["issues"] == []
    assert filtered["ai_analysis"]["unverified_issues"]


def test_genre_consistent_result_with_zero_issues_keeps_score():
    from core.quality_genre_evidence import filter_genre_guidance_claims

    result = {
        "passed": True, "score": 92.0, "issue": "", "suggestion": "继续强化查证动作",
        "ai_analysis": {
            "is_consistent": True, "score": 92, "issues": [],
            "suggestions": ["继续强化查证动作"], "forbidden_found": [],
            "missing_required": [],
        },
    }
    filtered = filter_genre_guidance_claims(result, "她核对编号并提出反证。")
    assert filtered["passed"] is True
    assert filtered["score"] == 92.0
    assert filtered.get("evaluation_status") is None
    assert filtered.get("not_evaluated") is None
    assert not filtered.get("unverified_findings")


def test_genre_claim_with_locatable_quote_remains_confirmed():
    from core.quality_genre_evidence import filter_genre_guidance_claims

    issue = {"issue": "直接罗列近未来科技设定", "quote": "静默显影液的具体功效是还原数据"}
    result = {
        "passed": False, "score": 45, "issue": issue,
        "ai_analysis": {"issues": [issue]},
    }
    filtered = filter_genre_guidance_claims(
        result, "她读到说明：静默显影液的具体功效是还原数据。",
    )
    assert filtered["passed"] is False
    assert filtered["issue"] == issue
    assert not filtered.get("unverified_findings")
