"""显式设定 MODIFY/DELETE/ADD 必须真实落盘，禁止 ID 空壳与假成功。"""
from __future__ import annotations

import pytest

from core.setting_card_manager import SettingCardManager
from core.setting_mutation_service import apply_setting_mutation, load_setting_ledger


@pytest.fixture(autouse=True)
def _reset_demand_parser_singleton():
    from core.user_demand_parser import UserDemandParser

    UserDemandParser.reset_instance()
    yield
    UserDemandParser.reset_instance()


def _isolated_parser():
    from core.user_demand_parser import UserDemandParser

    return UserDemandParser.get_instance()


def _project_with_character(tmp_path):
    SettingCardManager()._persist_ledger(tmp_path, {"setting_cards": [{
        "id": "character_linjiu", "name": "林旧", "card_type": "character",
        "entity_type": "character", "summary": "本书男主角，原名林旧。",
        "detail": {"summary": "本书男主角，原名林旧。"},
        "retrieval": {"aliases": ["林旧"]},
    }]})
    return tmp_path


def test_rename_updates_original_card_and_does_not_create_id_shell(tmp_path):
    _project_with_character(tmp_path)
    result = apply_setting_mutation(
        tmp_path, operation="MODIFY", setting_id="character_linjiu",
        target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
        target_setting="林旧", description="把林旧改成林澈",
    )

    assert result["success"] is True
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1
    assert cards[0]["id"] == "character_linjiu"
    assert cards[0]["name"] == "林澈"
    assert cards[0]["card_type"] == "character"
    assert not any(card.get("name") == "character_linjiu" for card in cards)


def test_delete_removes_only_target_and_reload_verifies(tmp_path):
    _project_with_character(tmp_path)
    result = apply_setting_mutation(
        tmp_path, operation="DELETE", setting_id="character_linjiu",
        target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
        target_setting="林旧", description="删除林旧",
    )

    assert result["success"] is True
    assert load_setting_ledger(tmp_path)["setting_cards"] == []


def test_unmapped_modify_requires_clarification_without_touching_ledger(tmp_path):
    _project_with_character(tmp_path)
    before = (tmp_path / "system/setting_ledger.json").read_bytes()
    result = apply_setting_mutation(
        tmp_path, operation="MODIFY", setting_id="character_linjiu",
        target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
        target_setting="林旧", description="让这个角色更有魅力",
    )

    assert result["success"] is False
    assert result["status"] == "clarification_required"
    assert "具体修改" in result["message"]
    assert (tmp_path / "system/setting_ledger.json").read_bytes() == before
    assert len(load_setting_ledger(tmp_path)["setting_cards"]) == 1


def test_field_modify_updates_detail_field_instead_of_rename(tmp_path):
    """GI-20261216-220542：把X的<字段>改成Y 是字段修改，不得当成改名（探针四例）。"""
    _project_with_character(tmp_path)
    cases = [
        ("把林旧的性格改成冷静寡言", "traits", "冷静寡言"),
        ("把林旧的能力改成时间暂停", "abilities", "时间暂停"),
        ("把林旧的目标改成寻找失踪的妹妹", "goals", "寻找失踪的妹妹"),
        ("把林旧的规则改成不得撒谎", "rules", "不得撒谎"),
    ]
    for description, field, value in cases:
        result = apply_setting_mutation(
            tmp_path, operation="MODIFY", setting_id="character_linjiu",
            target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
            target_setting="林旧", description=description,
        )
        assert result["success"] is True, (description, result)
        cards = load_setting_ledger(tmp_path)["setting_cards"]
        assert len(cards) == 1, description
        assert cards[0]["name"] == "林旧", f"{description} 被误当改名：{cards[0]['name']}"
        assert cards[0]["detail"][field] == [value], description


def test_field_modify_target_extraction_strips_field_suffix():
    """GI-20261216-220542：解析目标不得携带“的<字段>”后缀（否则目标查找落空）。"""
    parsed = _isolated_parser().parse_demand("把林旧的性格改成冷静寡言")
    assert parsed.target_settings == ["林旧"]


def _project_with_fields(tmp_path):
    SettingCardManager()._persist_ledger(tmp_path, {"setting_cards": [{
        "id": "character_linjiu", "name": "林旧", "card_type": "character",
        "entity_type": "character", "summary": "本书男主角，原名林旧。",
        "detail": {"summary": "本书男主角，原名林旧。",
                   "traits": ["沉默寡言"], "abilities": ["火球术", "时间暂停"], "goals": ["寻找妹妹"]},
        "retrieval": {"aliases": ["林旧"]},
    }]})
    return tmp_path


def test_field_delete_removes_only_field_not_whole_card(tmp_path):
    """GI-20261216-221000：删除X的<字段> 只移除对应字段条目，禁止整卡删除（探针三例）。"""
    cases = [
        ("删除林旧的性格", "traits"),
        ("删除林旧的能力", "abilities"),
        ("去掉林旧的目标", "goals"),
    ]
    for description, field in cases:
        _project_with_fields(tmp_path)
        result = apply_setting_mutation(
            tmp_path, operation="DELETE", setting_id="character_linjiu",
            target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
            target_setting="林旧", description=description,
        )
        assert result["success"] is True, (description, result)
        cards = load_setting_ledger(tmp_path)["setting_cards"]
        assert len(cards) == 1, f"{description} 误删整卡"
        assert cards[0]["name"] == "林旧", description
        assert not cards[0]["detail"].get(field), (description, cards[0]["detail"])


def test_field_delete_with_value_removes_only_that_entry(tmp_path):
    """带具体值的字段删除只移除该条目，其余条目与整卡保留。"""
    _project_with_fields(tmp_path)
    result = apply_setting_mutation(
        tmp_path, operation="DELETE", setting_id="character_linjiu",
        target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
        target_setting="林旧", description="删除林旧的能力：火球术",
    )

    assert result["success"] is True, result
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1
    assert cards[0]["detail"]["abilities"] == ["时间暂停"]


def test_field_delete_missing_field_reports_not_found_and_keeps_card(tmp_path):
    """删除不存在字段：明示 field_not_found，账本不动，绝不整卡删除。"""
    _project_with_fields(tmp_path)
    before = (tmp_path / "system/setting_ledger.json").read_bytes()
    result = apply_setting_mutation(
        tmp_path, operation="DELETE", setting_id="character_linjiu",
        target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
        target_setting="林旧", description="删除林旧的规则",
    )

    assert result["success"] is False
    assert result["status"] == "field_not_found"
    assert (tmp_path / "system/setting_ledger.json").read_bytes() == before
    assert len(load_setting_ledger(tmp_path)["setting_cards"]) == 1


def test_unknown_field_tail_delete_never_removes_whole_card(tmp_path):
    """带未识别字段限定的删除必须澄清，不得顺手删整卡。"""
    _project_with_fields(tmp_path)
    result = apply_setting_mutation(
        tmp_path, operation="DELETE", setting_id="character_linjiu",
        target_card={"id": "character_linjiu", "name": "林旧", "card_type": "character"},
        target_setting="林旧", description="删除林旧的武器",
    )

    assert result["success"] is False
    assert result["status"] == "clarification_required"
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1
    assert cards[0]["name"] == "林旧"


def test_delete_field_target_extraction_matches_entity_name():
    """自然解析：字段删除目标回到实体名本体（与 GI-221000 探针一致）。"""
    parsed = _isolated_parser().parse_demand("删除林旧的性格")
    assert parsed.target_settings == ["林旧"]


def test_add_creates_one_typed_card_and_reload_verifies(tmp_path):
    _project_with_character(tmp_path)
    result = apply_setting_mutation(
        tmp_path, operation="ADD", setting_id="林澈", target_card=None,
        target_setting="林澈", description="新增角色林澈",
    )

    assert result["success"] is True
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 2
    added = next(card for card in cards if card["name"] == "林澈")
    assert added["card_type"] == "character"
    assert added["id"]
    assert "新增角色林澈" in added["detail"]["user_description"]


def _two_named_cards(tmp_path):
    _project_with_character(tmp_path)
    ledger = load_setting_ledger(tmp_path)
    second = dict(ledger["setting_cards"][0])
    second["id"] = "character_b"
    ledger["setting_cards"].append(second)
    from core.atomic_write import write_json_atomic

    write_json_atomic(tmp_path / "system/setting_ledger.json", ledger)
