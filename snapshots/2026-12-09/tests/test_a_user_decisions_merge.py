# -*- coding: utf-8 -*-
"""A：用户钦定答案确定性入库（run10 R2 红线根因修复）。

run10 实证：第2轮「种子是地球带去的最后一批；孤独感来自通讯中断；温暖结局是菜终于结果了。确认创建工程」
走确认流时，答案整段被丢弃（confirm 只用 turn1 暂存 spec）→ 钦定三要素没进 core_details → 大纲自创悬疑线。
修复：确认流/提取流都把用户消息里的创作子句确定性并入 core_details（带【用户钦定】标记），动作命令与聊天噪声剔除。
"""
from core.ai_controller import _merge_user_decisions_into_spec


class TestUserDecisionsMerge:
    def test_confirm_message_answers_enter_core_details(self):
        spec: dict = {"core_details": []}
        _merge_user_decisions_into_spec(
            None, spec, "种子是地球带去的最后一批；孤独感来自通讯中断；温暖结局是菜终于结果了。确认创建工程"
        )
        joined = "\n".join(spec["core_details"])
        assert "种子是地球带去的最后一批" in joined
        assert "孤独感来自通讯中断" in joined
        assert "温暖结局是菜终于结果了" in joined
        assert all(e.startswith("【用户钦定】") for e in spec["core_details"])
        assert "确认创建工程" not in joined

    def test_chat_noise_and_commands_excluded(self):
        spec: dict = {}
        _merge_user_decisions_into_spec(
            None, spec, "帮我写个短篇小说吧。大概 2 章就行，每章 2000 字左右。直接开始吧。"
        )
        assert not spec.get("core_details")

    def test_dedup_no_repeat(self):
        spec: dict = {"core_details": ["【用户钦定】孤独感来自通讯中断"]}
        _merge_user_decisions_into_spec(None, spec, "孤独感来自通讯中断。确认")
        assert len([e for e in spec["core_details"] if "孤独感来自通讯中断" in e]) == 1

    def test_user_decisions_list_recorded(self):
        spec: dict = {}
        _merge_user_decisions_into_spec(None, spec, "温暖结局是菜终于结果了。确认创建")
        assert spec.get("user_decisions") == ["温暖结局是菜终于结果了"]
