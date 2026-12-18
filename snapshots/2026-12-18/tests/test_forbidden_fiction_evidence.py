"""禁令证据：虚构引文与原创连环案/既有作品引用的边界。"""
from __future__ import annotations


def test_fabricated_quote_not_hidden_by_another_confirmed_claim():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "她展开飞行翅膀，瞬间飞过城市。"
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [
            {"forbidden": "突然新增能力", "quote": content},
            {"forbidden": "突然新增能力", "quote": "他发射了激光"},
        ],
    }
    audited = audit_setting_compliance_result(result, content)
    assert len(audited["confirmed_forbidden_claims"]) == 1
    assert len(audited["fabricated_forbidden_claims"]) == 1
    assert audited["requires_review"] is True
    assert audited["evidence_conflict"] is True
    assert "他发射了激光" not in str(audited["issue"])


def test_original_serial_case_is_not_existing_fiction_reuse():
    """run018 attempt20：本书主线自带连环案，不能据此认定挪用外部作品。"""
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = (
        "那些被掩盖的罪恶现场再次浮现：螺旋状的干涸血迹、重叠在一起的指纹，"
        "以及一个穿着黑色风衣男子的侧脸——那是连环案中的凶手。"
        "“那个男人是……”她话未说完。"
    )
    audited = audit_setting_compliance_result({
        "passed": False, "score": 50, "score_before_forbidden_penalty": 92,
        "violated_forbidden": [{"forbidden": "沿用已有小说人物或案件", "quote": quote}],
    }, quote, {})
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unsupported_semantic_claims"]
    assert audited["score"] == 92


def test_generic_clown_word_is_not_existing_fiction_character_evidence():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = "“他不是小丑，也不是谁的替身，”她盯着档案上的面具标记，“他只是在利用这场恐慌。”"
    audited = audit_setting_compliance_result({
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "沿用已有小说人物或案件", "quote": quote}],
    }, quote, {})
    assert audited["confirmed_forbidden_claims"] == []


def test_passing_external_reference_is_unverified_not_confirmed_reuse():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = "“别把我当成福尔摩斯，”她合上档案，“我只核对这份编号记录。”"
    audited = audit_setting_compliance_result({
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "沿用已有小说人物或案件", "quote": quote}],
    }, quote, {})
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unverified_forbidden_claims"]
    assert audited["requires_review"] is True
    assert audited["evidence_conflict"] is False


def test_explicit_existing_fiction_reference_remains_confirmed():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = "他翻开档案说：“这一次我们要追查的，是福尔摩斯曾经面对过的那个旧案。”"
    audited = audit_setting_compliance_result({
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "沿用已有小说人物或案件", "quote": quote}],
    }, quote, {})
    assert len(audited["confirmed_forbidden_claims"]) == 1
