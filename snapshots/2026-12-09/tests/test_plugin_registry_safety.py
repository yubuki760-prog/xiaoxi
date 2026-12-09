"""插件注册表损坏保护与原子写入回归。"""
from __future__ import annotations

import json

from core.plugin_registry import PluginRegistry


def test_corrupt_registry_is_backed_up_before_reset(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text("{BROKEN", encoding="utf-8")

    registry = PluginRegistry(str(path))

    backups = list(tmp_path.glob("registry.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "{BROKEN"
    assert registry.list(active_only=False) == []
    assert json.loads(path.read_text(encoding="utf-8")) == {"plugins": []}


def test_non_list_plugins_is_invalid_and_backed_up(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"plugins": {}}), encoding="utf-8")

    registry = PluginRegistry(str(path))

    assert len(list(tmp_path.glob("registry.json.corrupt-*"))) == 1
    assert registry.list(active_only=False) == []


def test_non_dict_entries_are_ignored_not_crashing_list(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"plugins": ["bad", {"name": "ok"}]}), encoding="utf-8")

    registry = PluginRegistry(str(path))

    assert [item["name"] for item in registry.list(active_only=False)] == ["ok"]


def test_update_and_status_keep_existing_contract(tmp_path):
    path = tmp_path / "registry.json"
    registry = PluginRegistry(str(path))
    registry.update("newone", {"version": "9.9.9"})
    registry.set_status("newone", "loaded")
    registry.add_backup("newone", "backup.bak")

    entry = registry.get("newone")
    assert entry["version"] == "9.9.9"
    assert entry["load_status"] == "loaded"
    assert entry["backup_history"] == [{"path": "backup.bak", "timestamp": entry["backup_history"][0]["timestamp"]}]
    assert not list(tmp_path.glob("*.tmp"))
