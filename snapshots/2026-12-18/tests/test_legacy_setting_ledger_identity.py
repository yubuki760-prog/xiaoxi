"""Setting IDs must be unique and chapter-use marking must be ID-specific."""

from __future__ import annotations

from core.setting_ledger_manager import SettingLedgerManager


def _manager(tmp_path):
    manager = SettingLedgerManager(str(tmp_path), log_callback=lambda *_a, **_k: None)
    ledger = manager._load()
    ledger["categories"]["角色卡"] = {"count": 1, "settings": [{
        "id": "set_0001_0001",
        "name": "旧设定",
        "used_in_chapters": [],
    }]}
    return manager


def test_register_avoids_existing_generated_id(tmp_path):
    manager = _manager(tmp_path)
    expected = f"set_0001_{hash('新设定') % 10000:04d}"
    manager._cache["categories"]["角色卡"]["settings"].append({
        "id": expected, "name": "占用候选", "used_in_chapters": [],
    })

    new_id = manager.register_setting("新设定", "角色卡")

    assert new_id != expected
    ids = [item["id"] for item in manager.get_all_settings()]
    assert len(ids) == len(set(ids))


def test_mark_used_only_updates_exact_setting_id(tmp_path):
    manager = _manager(tmp_path)
    other = {
        "id": "set_0001_0002",
        "name": "另一设定",
        "used_in_chapters": [],
    }
    manager._cache["categories"]["角色卡"]["settings"].append(other)

    assert manager.mark_setting_used("set_0001_0002", 3) is True

    settings = manager.get_all_settings()
    by_id = {item["id"]: item for item in settings}
    assert by_id["set_0001_0002"]["used_in_chapters"] == [3]
    assert by_id["set_0001_0001"]["used_in_chapters"] == []


def test_empty_name_is_rejected_without_creating_entry(tmp_path):
    manager = _manager(tmp_path)

    try:
        result = manager.register_setting("   ", "角色卡")
    except ValueError:
        result = ""

    assert result == ""
    assert len(manager.get_all_settings()) == 1
