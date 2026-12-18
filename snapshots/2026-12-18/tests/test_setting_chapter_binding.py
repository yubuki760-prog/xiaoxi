"""applicable_chapters='all' 的全局设定在混合章节卡中仍应计入覆盖。"""
from core.setting_constraint_enforcer import SettingConstraintEnforcer


def test_all_chapter_card_remains_applicable_when_specific_cards_exist():
    cards = [
        {"name": "全局规则", "source": "outline_constraint",
         "applicable_chapters": " ALL ", "summary": "力量不可无代价复活。"},
        {"name": "第三章事件", "source": "plot",
         "chapter_num": 3, "summary": "第三章才揭示真相。"},
    ]
    report = SettingConstraintEnforcer().check_violations_batch(
        "本章遵守全局规则，没有复活。", cards, chapter_num=2,
    )
    assert report["checked_cards"] == 1
    assert report["covered_cards"] == 1
    assert report["coverage_score"] == 1.0
    assert report["coverage_scope"] == "chapter_bound_cards"
