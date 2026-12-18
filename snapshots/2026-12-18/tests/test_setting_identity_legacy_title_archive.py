"""GI-20261217-012714 回归：无 ID 仅 title 旧角色卡删除/改名归档与 _same_card_identity 判定。"""

from __future__ import annotations

import json

from core.setting_mutation_service import load_setting_ledger
from tests.test_setting_mutation_persistence import _project_with_character


# ---------------------------------------------------------------------------
# GI-20261217-012714 回归：无 ID 仅 title 的旧角色卡，删除/改名后漏归档
# ---------------------------------------------------------------------------
def test_same_card_identity_title_without_id_matches_legacy_card():
    """核心缺陷：磁盘旧卡无 id、无 name、只有 title=old_name，仍应判定为同卡。"""
    from core.setting_identity_assets import _same_card_identity
    legacy = {"title": "林旧", "card_type": "character"}
    ledger_card = {"id": "character_linjiu", "name": "林旧", "card_type": "character"}
    assert _same_card_identity(legacy, ledger_card, "林旧") is True


def test_same_card_identity_name_without_id_still_matches():
    """回归：无 ID 但有 name 的旧卡应继续命中。"""
    from core.setting_identity_assets import _same_card_identity
    legacy = {"name": "林旧", "card_type": "character"}
    ledger_card = {"id": "character_linjiu", "name": "林旧", "card_type": "character"}
    assert _same_card_identity(legacy, ledger_card, "林旧") is True


def test_same_card_identity_title_and_id_both_present_still_id_wins():
    """回归：双方都有稳定 id，仍以 id 为准（GI-20261216-230917 不被回滚）。"""
    from core.setting_identity_assets import _same_card_identity
    legacy = {"id": "character_other", "title": "林旧", "card_type": "character"}
    ledger_card = {"id": "character_linjiu", "name": "林旧", "card_type": "character"}
    assert _same_card_identity(legacy, ledger_card, "林旧") is False


def test_same_card_identity_cross_type_same_title_not_matched():
    """回归：跨类型同名/同 title 不得误伤（location 与 character）。"""
    from core.setting_identity_assets import _same_card_identity
    legacy = {"title": "林旧", "card_type": "location"}
    ledger_card = {"id": "character_linjiu", "name": "林旧", "card_type": "character"}
    assert _same_card_identity(legacy, ledger_card, "林旧") is False


def test_delete_archives_title_only_legacy_character(tmp_path):
    """集成：DELETE 操作后，title-only 无 id 旧角色卡应归档而不是残留。"""
    from core.setting_identity_assets import archive_card_files

    _project_with_character(tmp_path)
    legacy_path = tmp_path / "03_设定/设定卡片/character/legacy_only_title.json"
    legacy_path.parent.mkdir(parents=True, exist_ok=True)
    legacy_path.write_text(
        json.dumps({"title": "林旧", "card_type": "character"}, ensure_ascii=False),
        encoding="utf-8-sig",
    )

    ledger = load_setting_ledger(tmp_path)
    character = ledger["setting_cards"][0]
    moved = archive_card_files(tmp_path, character, "林旧")
    assert any("legacy_only_title" in m for m in moved), (
        f"title-only 无 id 旧卡应被归档，实际 moved={moved}"
    )
    assert not legacy_path.exists(), "归档后原文件应消失"


def test_rename_archives_title_only_legacy_character(tmp_path):
    """集成：MODIFY 改名后，title-only 无 id 旧角色卡应归档。"""
    from core.setting_identity_assets import archive_card_files

    _project_with_character(tmp_path)
    legacy_path = tmp_path / "03_设定/设定卡片/character/legacy_title.json"
    legacy_path.parent.mkdir(parents=True, exist_ok=True)
    legacy_path.write_text(
        json.dumps({"title": "林旧", "card_type": "character"}, ensure_ascii=False),
        encoding="utf-8-sig",
    )

    ledger = load_setting_ledger(tmp_path)
    character = ledger["setting_cards"][0]
    character_renamed = dict(character)
    character_renamed["name"] = "林澈"
    # MODIFY 场景归档入口使用旧名字 original_name="林旧"
    moved = archive_card_files(tmp_path, character, "林旧")
    assert any("legacy_title" in m for m in moved), (
        f"改名后 title-only 旧卡应被归档，实际 moved={moved}"
    )
    assert not legacy_path.exists()


def test_title_only_duplicate_files_all_archived(tmp_path):
    """集成：目录中两张同 title 无 id 的旧卡都应归档。"""
    from core.setting_identity_assets import archive_card_files

    _project_with_character(tmp_path)
    card_dir = tmp_path / "03_设定/设定卡片/character"
    card_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("legacy_a.json", "legacy_b.json"):
        (card_dir / fname).write_text(
            json.dumps({"title": "林旧", "card_type": "character"}, ensure_ascii=False),
            encoding="utf-8-sig",
        )

    ledger = load_setting_ledger(tmp_path)
    character = ledger["setting_cards"][0]
    moved = archive_card_files(tmp_path, character, "林旧")
    moved_basenames = [m.split("/")[-1] for m in moved]
    assert "legacy_a.json" in moved_basenames or any("legacy_a" in b for b in moved_basenames), moved_basenames
    assert "legacy_b.json" in moved_basenames or any("legacy_b" in b for b in moved_basenames), moved_basenames
