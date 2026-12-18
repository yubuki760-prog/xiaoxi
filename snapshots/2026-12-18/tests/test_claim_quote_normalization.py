"""禁令专项与综合评分必须共用同一套引文定位口径。"""
from __future__ import annotations


def test_setting_claim_uses_normalized_quote_matcher():
    from core.quality_claim_evidence import quote_found_in_chapter

    content = "沈砚秋说：“检测到未知病毒攻击模式。”她迅速敲击键盘。"
    quote = '沈砚秋说:"检测到未知病毒攻击模式。"她迅速敲击键盘。'
    assert quote_found_in_chapter(quote, content) is True
    assert quote_found_in_chapter("他发射了激光", content) is False


def test_single_pronoun_prefix_variation_is_locatable_not_fabricated():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = (
        "她猛地打开门，手中的裁纸刀指向门口：等等，我有证据！"
        "随着她的动作，防暴队员立刻举起了盾牌，电击枪对准了她。"
        "沈砚秋没有丝毫退缩，反而向前迈了一步，大声喊道："
        "我可以看到你们身上的编号！你们没有佩戴执法记录仪的授权章！"
        "这不符合安全局的规定！"
    )
    quote = content.replace("她猛地打开门", "沈砚秋猛地打开门", 1)
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": quote}],
    }
    audited = audit_setting_compliance_result(result, content)
    assert audited["fabricated_forbidden_claims"] == []
    assert len(audited["unverified_forbidden_claims"]) == 1


def test_short_quote_with_single_clause_variation_is_partial_not_fabricated():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = (
        "门外的防暴靴子踩过积水，沉重的撞击声一下下落在门板上。"
        "沈砚秋握紧裁纸刀，快速扫过桌面和窗台，寻找可能的退路。"
        "更重要的是，对方并没有立刻进入室内搜捕，而是在门口停留了片刻，"
        "似乎在等待某种信号确认，或者是在检查她的反应。"
    )
    quote = (
        "沈砚秋知道对方并没有立刻进入室内搜捕，而是在门口停留了片刻，"
        "似乎在等待某种信号确认，或者是在检查她的反应"
    )
    audited = audit_setting_compliance_result({
        "passed": False, "score": 45,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": quote}],
    }, content, {})
    assert audited["fabricated_forbidden_claims"] == []
    assert len(audited["unverified_forbidden_claims"]) == 1


def test_completely_unrelated_quote_is_still_fabricated():
    from core.quality_claim_evidence import quote_found_in_chapter

    content = "沈砚秋的手指在虚拟键盘上飞速敲击，试图重建人偶的数据链路。"
    quote = "他发射激光摧毁了整座城市，随后飞向太空。"
    assert quote_found_in_chapter(quote, content) is False


def test_long_quote_with_extra_unlocated_tail_needs_review_not_confirmation():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = (
        "沈砚秋的手指在虚拟键盘上飞速敲击，试图重建人偶的数据链路。"
        "但每一次输入指令，都会遇到莫名的阻碍。"
    )
    quote = (
        "沈砚秋的手指在虚拟键盘上飞速敲击，试图重建人偶的数据链路。"
        "但每一次输入指令，都会遇到莫名的阻碍——像是有一双无形的大手。"
    )
    result = {
        "passed": False, "score": 50, "score_before_forbidden_penalty": 85,
        "violated_forbidden": [{"forbidden": "沿用旧作人物", "quote": quote}],
    }

    audited = audit_setting_compliance_result(result, content)

    assert audited["confirmed_forbidden_claims"] == []
    assert len(audited["unverified_forbidden_claims"]) == 1
    assert audited["fabricated_forbidden_claims"] == []
    assert audited["requires_review"] is True
    assert audited["score"] == 85


def test_partial_quote_blocks_automatic_redline_and_setting_penalties():
    from core.quality_parse_penalties import (
        _psr_apply_red_lines,
        _psr_setting_record_penalty,
    )

    content = "她修好收音机并听见雨声。"
    quote = "她修好收音机并听见雨声——其实城市已经毁灭。"
    redline_data = {
        "_evidence_check_enabled": True, "_chapter_content": content,
        "_task_plan": {}, "unverified_findings": [], "issues": [],
        "red_lines_violations": [{"rule_id": "fabricated", "quote": quote}],
    }
    setting_data = {
        "_evidence_check_enabled": True, "_chapter_content": content,
        "_task_plan": {}, "unverified_findings": [], "issues": [],
    }

    assert _psr_apply_red_lines(redline_data, {"fabricated": -30}) == 0
    assert _psr_setting_record_penalty(
        {"quote": quote, "penalty": -30}, "用户拒绝项", setting_data,
    ) == 0
    assert len(redline_data["unverified_findings"]) == 1
    assert len(setting_data["unverified_findings"]) == 1
    assert redline_data["issues"] == []
    assert setting_data["issues"] == []


