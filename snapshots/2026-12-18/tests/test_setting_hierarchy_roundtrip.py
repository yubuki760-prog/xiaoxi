"""核心层级 0 是旧账本合法值，导入导出不得夹成表层 1。"""

from core.setting_unified_repository import SelfHealLevel, SettingUnifiedRepository


def test_deep_card_imports_and_exports_as_deep(tmp_path):
    repo = SettingUnifiedRepository()
    assert repo.initialize(str(tmp_path), self_heal_level=SelfHealLevel.CONSERVATIVE)
    ledger = {
        "deep_settings": [{
            "card_id": "core-rule",
            "name": "世界底层规则",
            "content": "灵能不可凭空产生",
        }],
        "surface_settings": [{
            "card_id": "surface-rule",
            "name": "当前公开常识",
            "content": "人人皆知灵能昂贵",
        }],
    }

    result = repo.import_from_ledger(ledger)
    exported = repo.export_to_ledger()

    assert result["imported"] == 2
    core_card = repo.get_card("core-rule")
    surface_card = repo.get_card("surface-rule")
    assert core_card is not None
    assert surface_card is not None
    assert core_card.hierarchy_level == 0
    assert surface_card.hierarchy_level == 1
    assert [card["card_id"] for card in exported["deep_settings"]] == ["core-rule"]
    assert {card["card_id"] for card in exported["surface_settings"]} == {"surface-rule"}
