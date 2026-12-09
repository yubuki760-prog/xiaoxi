"""F6 实体命名污染 RED 测试（2026-12-03 用户新口径批次）。

病灶（run8b/run9 实证）：
1. README 主角丢字成"角是在空间站种菜的宇"——dialog_analyzer 字符类正则
   [主角|主人公|…] 是单字符类只匹配"主"，再从"角是…"贪婪截 10 字；
2. 设定卡文件名 = 用户输入句子中段切片（text[:10] / text[:24]），
   如"科幻的，主角是在空间.json"；
3. project_plan selling_points = 用户聊天碎片（"用户: 帮我写个短篇小说吧。"
   "大概 2 章就行，每章 2000 字左右。"等噪声原文直灌）。
"""

from core.dialog_analyzer import DialogAnalyzer
from core.project_plan_builder import ProjectPlanBuilder
from core.semantic_setting_classifier import SemanticSettingClassifier
from core.setting_card_manager import SettingCardManager


class TestMainCharacterNoCharLoss:
    def test_description_not_truncated(self):
        spec = DialogAnalyzer()._extract_with_rules(
            "主角是在空间站种菜的宇航员，一个人待了很久。"
        )
        assert spec.get("main_character") == "在空间站种菜的宇航员"

    def test_named_character_still_works(self):
        spec = DialogAnalyzer()._extract_with_rules("主角叫林风，是个剑客。")
        assert spec.get("main_character") == "林风"


class TestCardNamingClauseBoundary:
    def test_name_ends_at_clause(self):
        c = object.__new__(SemanticSettingClassifier)
        name = c._extract_name_from_text("种子是地球带去的最后一批，是仅存的希望。")
        assert name == "种子是地球带去的最后一批"

    def test_short_text_returns_none(self):
        c = object.__new__(SemanticSettingClassifier)
        assert c._extract_name_from_text("短") is None

    def test_supplement_card_name_clause(self):
        m = SettingCardManager()
        cards: list = []
        m._try_supplement_from_core_detail(
            "种子是地球带去的最后一批，是仅存的希望。", cards, set(), "科幻", ()
        )
        assert cards and cards[0]["name"] == "种子是地球带去的最后一批"


class TestChatNoiseNotCarded:
    def test_supplement_skips_chat_request(self):
        m = SettingCardManager()
        cards: list = []
        m._try_supplement_from_core_detail(
            "用户: 帮我写个短篇小说吧。", cards, set(), "科幻", ()
        )
        assert cards == [], f"聊天请求被建卡: {[c.get('name') for c in cards]}"


class TestSellingPointsNotChatFragments:
    def test_fallback_plan_filters_noise(self):
        spec = {
            "main_character": "在空间站种菜的宇航员",
            "genre": "科幻",
            "setting_ledger": {
                "surface_settings": [
                    "用户: 帮我写个短篇小说吧。",
                    "科幻的，主角是在空间站种菜的宇航员，一个人待了很久，\n有点孤独，但最后要是温暖的。",
                    "大概 2 章就行，每章 2000 字左右。",
                ],
                "deep_settings": [],
                "writing_requirements": [],
                "user_rejections": [],
            },
            "core_details": ["种子是地球带去的最后一批；孤独感来自通讯中断；温暖结局是菜终于结果了"],
        }
        plan = ProjectPlanBuilder()._build_semantic_fallback_plan(spec)
        sp = plan.get("selling_points") or []
        assert sp, "selling_points 为空"
        joined = "|".join(sp)
        assert "帮我写" not in joined, f"聊天请求混入卖点: {sp}"
        assert "字左右" not in joined and "章就行" not in joined, f"格式说明混入卖点: {sp}"
        assert not any(x.startswith("用户") for x in sp), f"发言前缀未剥离: {sp}"
        assert "\n" not in joined, f"换行碎片未清理: {sp}"
        assert "宇航员" in joined or "种子" in joined, f"真实设定丢失: {sp}"
