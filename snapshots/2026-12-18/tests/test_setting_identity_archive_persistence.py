"""设定重名消歧、新增唯一性、删除归档与主角身份同步回归。"""

from __future__ import annotations

from core.atomic_write import write_json_atomic
from core.setting_mutation_service import apply_setting_mutation, load_setting_ledger
from tests.test_setting_mutation_persistence import _project_with_character


def _two_named_cards(tmp_path):
    _project_with_character(tmp_path)
    ledger = load_setting_ledger(tmp_path)
    second = dict(ledger["setting_cards"][0])
    second["id"] = "character_b"
    ledger["setting_cards"].append(second)
    write_json_atomic(tmp_path / "system/setting_ledger.json", ledger)


def test_duplicate_name_modify_and_delete_require_disambiguation(tmp_path):
    from core.atomic_write import write_json_atomic

    _two_named_cards(tmp_path)
    for operation, description in (("MODIFY", "把林旧改成林澈"), ("DELETE", "删除林旧")):
        result = apply_setting_mutation(
            tmp_path, operation=operation, setting_id="林旧",
            target_card=None, target_setting="林旧", description=description,
        )
        assert result["success"] is False
        assert result["status"] == "clarification_required"
        assert len(result["candidates"]) == 2
        cards = load_setting_ledger(tmp_path)["setting_cards"]
        assert len(cards) == 2
        assert all(card["name"] == "林旧" for card in cards)
        # 每个操作都从同样的两张卡开始，避免前一用例影响后一用例。
        if operation == "MODIFY":
            cards[0]["name"] = cards[1]["name"] = "林旧"
            write_json_atomic(tmp_path / "system/setting_ledger.json", {"setting_cards": cards})


def test_add_after_rename_old_name_uses_unique_id_and_no_duplicate(tmp_path):
    _project_with_character(tmp_path)
    first = apply_setting_mutation(
        tmp_path, operation="MODIFY", setting_id="character_linjiu",
        target_card=None, target_setting="林旧", description="把林旧改成林澈",
    )
    assert first["success"] is True

    added = apply_setting_mutation(
        tmp_path, operation="ADD", setting_id="林旧", target_card=None,
        target_setting="林旧", description="新增角色林旧",
    )

    assert added["success"] is True, added
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 2
    assert len({card["id"] for card in cards}) == 2
    assert len([card for card in cards if card["name"] == "林旧"]) == 1


def test_delete_archives_single_card_and_quality_context_excludes_it(tmp_path):
    from core.quality_context_assembler import assemble_quality_context

    _project_with_character(tmp_path)
    card_dir = tmp_path / "03_设定/设定卡片/character"
    card_dir.mkdir(parents=True, exist_ok=True)
    old_file = card_dir / "001_林旧.json"
    old_file.write_text(
        __import__("json").dumps(load_setting_ledger(tmp_path)["setting_cards"][0], ensure_ascii=False),
        encoding="utf-8",
    )

    result = apply_setting_mutation(
        tmp_path, operation="DELETE", setting_id="character_linjiu",
        target_card=None, target_setting="林旧", description="删除林旧",
    )

    assert result["success"] is True
    context = assemble_quality_context(None, {"project_dir": str(tmp_path)}, project_dir=tmp_path)
    assert context is not None
    assert all(card.get("name") != "林旧" for card in context["characters"])
    assert not old_file.exists()
    assert list((tmp_path / "system/backups/setting_cards").glob("*.json"))


def test_delete_does_not_archive_same_name_other_entity_files(tmp_path):
    """GI-20261216-230917：删除角色不得连带归档同名异 ID/异类型的地点单卡。"""
    from core.setting_card_manager import SettingCardManager

    _project_with_character(tmp_path)
    location = {
        "id": "location_same", "name": "林旧", "card_type": "location",
        "entity_type": "location", "summary": "location:林旧",
        "detail": {"summary": "location:林旧"}, "retrieval": {"aliases": []},
    }
    ledger = load_setting_ledger(tmp_path)
    ledger["setting_cards"].append(location)
    SettingCardManager()._persist_ledger(tmp_path, ledger)
    character = load_setting_ledger(tmp_path)["setting_cards"][0]
    location_dir = tmp_path / "03_设定/设定卡片/location"
    assert list(location_dir.glob("*.json")), "前置：地点单卡文件应存在"

    result = apply_setting_mutation(
        tmp_path, operation="DELETE", setting_id="character_linjiu",
        target_card=character, target_setting="林旧", description="删除林旧",
    )

    assert result["success"] is True, result
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert [card["id"] for card in cards] == ["location_same"]
    assert list(location_dir.glob("*.json")), "同名地点单卡文件被误归档"
    assert not list((tmp_path / "03_设定/设定卡片/character").glob("*.json")), "角色单卡文件应已归档"


def test_rename_does_not_archive_same_name_other_entity_files(tmp_path):
    """GI-20261216-230917：MODIFY 改名不得按旧名误归档同名异类资产。"""
    from core.setting_card_manager import SettingCardManager

    _project_with_character(tmp_path)
    location = {
        "id": "location_same", "name": "林旧", "card_type": "location",
        "entity_type": "location", "summary": "location:林旧",
        "detail": {"summary": "location:林旧"}, "retrieval": {"aliases": []},
    }
    ledger = load_setting_ledger(tmp_path)
    ledger["setting_cards"].append(location)
    SettingCardManager()._persist_ledger(tmp_path, ledger)
    character = load_setting_ledger(tmp_path)["setting_cards"][0]
    location_dir = tmp_path / "03_设定/设定卡片/location"

    result = apply_setting_mutation(
        tmp_path, operation="MODIFY", setting_id="character_linjiu",
        target_card=character, target_setting="林旧", description="把林旧改成林澈",
    )

    assert result["success"] is True, result
    assert list(location_dir.glob("*.json")), "改名按旧名误归档了同名地点单卡文件"


def test_rename_synchronizes_unique_protagonist_identity_and_task_plan(tmp_path):
    from core.task_planner import TaskPlanner

    _project_with_character(tmp_path)
    planner = TaskPlanner(project_dir=str(tmp_path))
    assert planner._save_plan({
        "task_id": "task-1", "main_character": "林旧",
        "spec": {"main_character": "林旧"}, "writing_constraints": {"protagonist_name": "林旧"},
    })

    result = apply_setting_mutation(
        tmp_path, operation="MODIFY", setting_id="character_linjiu",
        target_card=None, target_setting="林旧", description="把林旧改成林澈",
        identity_fields={"main_character": "林旧"},
    )

    assert result["success"] is True
    ledger = load_setting_ledger(tmp_path)
    assert ledger["main_character"] == "林澈"
    plan = TaskPlanner(project_dir=str(tmp_path)).get_plan("task-1")
    assert plan["main_character"] == "林澈"
    assert plan["spec"]["main_character"] == "林澈"
    assert plan["writing_constraints"]["protagonist_name"] == "林澈"
