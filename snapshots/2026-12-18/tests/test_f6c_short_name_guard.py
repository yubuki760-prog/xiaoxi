# -*- coding: utf-8 -*-
"""F6c：core_details 补卡的首子句命名加 ≤5 字拦截（与 semantic_setting_classifier 同口径）。

run10 实证：'科幻的，主角是在空间站种菜的宇航员，…' 首子句「科幻的」（3字）成了角色卡名。
短碎片首子句不是合法卡名——跳过建卡（与语义分类器 _extract_name_from_text 的 ≤5→None 一致）。
"""
from core.setting_card_manager import SettingCardManager


def _mgr() -> SettingCardManager:
    return object.__new__(SettingCardManager)


class TestShortFirstClauseNoCard:
    def test_3char_clause_skipped(self):
        m = _mgr()
        cards: list = []
        m._try_supplement_from_core_detail(
            "科幻的，主角是在空间站种菜的宇航员，一个人待了很久。", cards, set(), "科幻", ()
        )
        assert cards == []

    def test_long_clause_still_builds(self):
        m = _mgr()
        cards: list = []
        m._try_supplement_from_core_detail(
            "红宝石番茄是空间站主力品种，果皮厚耐储运。", cards, set(), "科幻", ()
        )
        assert len(cards) == 1
        assert cards[0]["name"] == "红宝石番茄是空间站主力品种"
