"""真实 run_013：禁令语义支持与混合证据不得互相覆盖。"""
from __future__ import annotations


def test_coincidence_claim_requires_actual_case_shortcut_in_quote():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = (
        "紧接着是一阵急促的电子解锁声，防盗门的电子锁被远程破解了。"
        "她抬头看向门口，握紧了工具。"
    )
    result = {
        "passed": False, "score": 50, "score_before_forbidden_penalty": 85,
        "violated_forbidden": [{"forbidden": "巧合解决案件", "quote": content}],
    }
    audited = audit_setting_compliance_result(result, content)
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unsupported_semantic_claims"]
    assert audited["score"] == 85


def test_real_coincidental_evidence_shortcut_remains_confirmed():
    from core.quality_claim_evidence import audit_setting_compliance_result

    content = "她恰好捡到凶手遗失的关键录音，立刻锁定了真凶。"
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "巧合解决案件", "quote": content}],
    }
    audited = audit_setting_compliance_result(result, content)
    assert len(audited["confirmed_forbidden_claims"]) == 1


def test_unscoped_new_ability_label_without_concrete_power_is_not_confirmed():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = "血迹在戒指内侧浮现，重叠的指纹层层叠加，她惊恐地后退。"
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": quote}],
    }
    audited = audit_setting_compliance_result(result, quote, {})
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unsupported_semantic_claims"]


def test_specific_authoritative_rule_violation_remains_confirmed():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = "她看见远处地下室里的受害者，尽管早期只能察觉物品篡改痕迹。"
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{
            "forbidden": "突然新增能力", "quote": quote,
            "violated_rule": "early 仅能察觉物品被篡改痕迹",
        }],
    }
    audited = audit_setting_compliance_result(result, quote, {})
    assert len(audited["confirmed_forbidden_claims"]) == 1


def test_calm_investigator_is_not_protagonist_cold_detective_claim():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = "调查员接住婚戒，平静地说：别动。"
    content = "沈砚秋哭喊着想要解释。" + quote
    result = {
        "passed": False, "score": 50,
        "violated_forbidden": [{"forbidden": "冷面神探", "quote": quote}],
    }
    audited = audit_setting_compliance_result(result, content, {})
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unsupported_semantic_claims"]


def test_independent_project_plan_power_system_enters_authorization_context(tmp_path):
    import json

    from core.ability_claim_authorization import authorized_ability_text

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "power_system": {"early": "被动感知期：仅能察觉物品被篡改的痕迹"},
    }, ensure_ascii=False), encoding="utf-8")
    text = authorized_ability_text({"project_dir": str(tmp_path)})
    assert "被动感知期" in text
    assert "物品被篡改" in text


def test_short_threat_dialogue_is_not_villain_long_exposition():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = (
        "中年调查员的声音冷硬如铁，“以及你在培养皿中显现出的画面——"
        "那是受害者临终前的记忆。沈砚秋，你以为自己在修复物品，"
        "其实是在挖掘被资本刻意抹去的罪恶现场。”"
    )
    audited = audit_setting_compliance_result({
        "passed": False, "score": 45,
        "violated_forbidden": [{"forbidden": "反派长篇解释", "quote": quote}],
    }, quote, {})
    assert audited["confirmed_forbidden_claims"] == []
    assert audited["unsupported_semantic_claims"]


def test_real_long_villain_worldview_exposition_remains_confirmed():
    from core.quality_claim_evidence import audit_setting_compliance_result

    quote = (
        "反派推了推眼镜，开始解释：“你以为静默只是违禁试剂？它其实是资本用来清洗记忆的工具。"
        "二十年前，第一批实验体被送进地下实验室，我们在他们的神经里植入了受害者的记忆。"
        "城市安全局、修复师协会和那些企业从来都是一伙的，所谓案件不过是分配样本的仪式。"
        "现在我要把这套机制完整告诉你，包括每次实验的编号、剂量和掩盖方式。”"
    )
    audited = audit_setting_compliance_result({
        "passed": False, "score": 45,
        "violated_forbidden": [{"forbidden": "反派长篇解释", "quote": quote}],
    }, quote, {})
    assert len(audited["confirmed_forbidden_claims"]) == 1
