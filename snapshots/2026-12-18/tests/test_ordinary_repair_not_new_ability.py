"""职业修复师使用普通工具不等于突然新增超能力。"""
from __future__ import annotations

from core.quality_claim_evidence import audit_setting_compliance_result


def _result(quote: str):
    return {
        "passed": False, "score": 65, "issue": "突然新增能力",
        "violated_forbidden": [{"forbidden": "突然新增能力", "quote": quote}],
    }


def test_microscope_keyboard_and_data_link_are_ordinary_repair_actions():
    quote = (
        "她利用手中的工具剥离芯片碎片，将其放入显微镜下观察。"
        "随后手指在虚拟键盘上敲击，试图重建人偶的数据链路。"
    )
    result = audit_setting_compliance_result(_result(quote), quote, {})
    assert result["confirmed_forbidden_claims"] == []
    assert result["unsupported_semantic_claims"]
    assert result["evidence_conflict"] is False


def test_actual_new_superpower_is_not_whitelisted_as_repair():
    quote = "她双眼发出激光，徒手飞起越过高墙，并用读心术读取对方记忆。"
    result = audit_setting_compliance_result(_result(quote), quote, {})
    assert len(result["confirmed_forbidden_claims"]) == 1
