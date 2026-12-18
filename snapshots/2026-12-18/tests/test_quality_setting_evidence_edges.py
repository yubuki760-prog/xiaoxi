"""设定质检证据的异常结构、双语卡片与真实零覆盖边界。"""

from __future__ import annotations


def test_setting_compliance_dict_violation_does_not_crash_check():
    """真实 call_0159：模型把 violated_forbidden 返成对象，join 崩溃会让整项未评估。"""
    from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin

    class Host(QualityAIConsistencyMixin):
        def _call_model(self, *_args, **_kwargs):
            return {
                "passed": False, "score": 65,
                "violated_forbidden": [
                    {"forbidden": "突然新增能力", "quote": "她突然飞起"},
                    {"rule": "巧合解决案件", "evidence": "恰好捡到钥匙"},
                ],
            }

        def _log(self, *_args, **_kwargs):
            pass

        def _setting_authorized_context(self, _plan):
            return ""

        def _ai_pass_result(self, msg):
            return {"passed": False, "score": None, "issue": msg}

        def _ai_check_exception(self, name, exc):
            return {"passed": False, "score": None, "issue": f"{name}: {exc}",
                    "is_exception": True}

    result = Host()._check_setting_compliance_ai(
        "她突然飞起，恰好捡到钥匙。", 1, {},
    )
    assert result.get("is_exception") is not True
    assert result["passed"] is False
    assert "突然新增能力" in result["issue"]
    assert "巧合解决案件" in result["issue"]


def test_bilingual_card_matches_chinese_name_and_checked_zero_is_real():
    """真实 run_012：卡片名 '算法熵增税 (Algorithmic Entropy Tax)'，正文只有中文仍判0%。"""
    from core.setting_constraint_enforcer import SettingConstraintEnforcer

    check_violations_batch = SettingConstraintEnforcer().check_violations_batch
    card = {"name": "算法熵增税 (Algorithmic Entropy Tax)", "summary": "预测流程"}
    report = check_violations_batch(
        "广播提示算法熵增税已经触发，她立刻关闭接口。", [card], chapter_num=1,
    )
    assert report["checked_cards"] == 1
    assert report["coverage_score"] == 1.0

    missing = check_violations_batch("她在雨里修好旧义肢。", [card], chapter_num=1)
    assert missing["checked_cards"] == 1
    assert missing["coverage_score"] == 0.0

    assert check_violations_batch("正文", [], 1)["checked_cards"] == 0

    requirement = {"name": "【用户钦定】书名：雨夜修件人", "source": "core_details"}
    mixed = check_violations_batch(
        "广播提示算法熵增税已经触发。", [requirement, card], chapter_num=1,
    )
    assert mixed["checked_cards"] == 1
    assert mixed["coverage_score"] == 1.0
    assert mixed["violation_checked_cards"] == 2
