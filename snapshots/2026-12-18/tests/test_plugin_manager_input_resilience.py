"""P357: 插件 capability 与自动注册表坏结构不得污染路由/中断查询。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.plugin_manager import Plugin, PluginManager


class _Stub(Plugin):
    def __init__(self, caps, manifest=None):
        super().__init__()
        self._caps = caps
        self._manifest = manifest

    def get_capabilities(self):
        if isinstance(self._caps, Exception):
            raise self._caps
        return self._caps

    def get_manifest(self):
        if isinstance(self._manifest, Exception):
            raise self._manifest
        return self._manifest if self._manifest is not None else super().get_manifest()

    def execute(self, action, params):
        return {"success": True, "action": action, "params": params}


def _manager(tmp_path: Path) -> PluginManager:
    manager = PluginManager.__new__(PluginManager)
    manager.log_callback = None
    manager.plugin_instances = {}
    manager.plugins = manager.plugin_instances
    manager.plugin_files = {"stub": str(tmp_path / "stub.py")}
    manager.action_registry = {}
    manager.plugin_registry = {}
    manager.failed_plugins = []
    manager.plugin_manifests = {}
    manager.manager_version = "test"
    manager._auto_plugins_enabled = True
    manager._auto_registry_file = str(tmp_path / "registry.json")
    manager._auto_errors_file = str(tmp_path / "errors.json")
    manager.auto_plugins_dir = str(tmp_path / "auto")
    manager._file_lock = __import__("threading").Lock()
    return manager


def _write_json(path: str | None, value: Any) -> None:
    assert path is not None
    Path(path).write_text(json.dumps(value), encoding="utf-8")


def _path(value: str | None) -> Path:
    assert value is not None
    return Path(value)


def test_invalid_capabilities_are_not_returned_or_registered(tmp_path):
    manager = _manager(tmp_path)
    caps = [
        None,
        "bad",
        {"description": "missing action"},
        {"action": ""},
        {"action": 7},
        {"action": "good", "params_schema": {"type": "object"}},
    ]
    plugin = _Stub(caps)
    manager.plugin_instances["stub"] = plugin
    manager.plugin_manifests["stub"] = manager._build_manifest("stub", plugin)

    result = manager.get_all_capabilities()
    assert [cap["action"] for cap in result] == ["good"]
    assert result[0]["plugin"] == "stub"
    assert result[0]["version"] == Plugin.version

    manager._build_action_registry()
    assert manager.action_registry == {"good": "stub"}
    assert set(manager.plugin_registry) == {"good"}


def test_non_iterable_capabilities_and_manifest_exception_do_not_break_all(tmp_path):
    manager = _manager(tmp_path)
    manager.plugin_instances["bad"] = _Stub(None, manifest=RuntimeError("manifest"))
    manager.plugin_instances["good"] = _Stub([{"action": "ok"}])
    manager.plugin_manifests = {}

    result = manager.get_all_capabilities()
    assert [cap["action"] for cap in result] == ["ok"]
    listing = manager.get_plugin_list()
    assert {item["key"] for item in listing} == {"bad", "good"}
    bad_item = next(item for item in listing if item["key"] == "bad")
    assert bad_item["name"] == "bad"


def test_execute_action_bad_params_and_bad_action_do_not_crash(tmp_path):
    manager = _manager(tmp_path)
    plugin = _Stub([{"action": "ok"}])
    manager.plugin_instances["stub"] = plugin
    manager.action_registry["ok"] = "stub"
    assert manager.execute_action("ok", None)["success"] is True
    assert manager.execute_action("ok", ["bad"])["success"] is False
    assert manager.execute_action(None, {})["success"] is False


def test_auto_registry_bad_root_and_rows_are_normalized(tmp_path):
    manager = _manager(tmp_path)
    _write_json(manager._auto_registry_file, {"plugins": [
        None, 7, "bad", {"filename": "a.py", "usage_count": "3", "is_active": 1},
        {"filename": "b.py", "usage_count": -2, "is_active": False},
    ], "last_scan": "x", "total_loaded": "bad"})
    registry = manager._load_auto_registry()
    assert [p["filename"] for p in registry["plugins"]] == ["a.py", "b.py"]
    stats = manager._get_auto_plugin_statistics()
    assert stats["total_plugins"] == 2
    assert stats["active_plugins"] == 1
    assert stats["total_usage"] == 3
    assert manager.get_auto_plugin_list() == registry["plugins"]


def test_auto_errors_bad_rows_do_not_crash_filter(tmp_path):
    manager = _manager(tmp_path)
    _write_json(manager._auto_errors_file, {"errors": [
        None, {"filename": "a.py", "error": "x"}, {"filename": "b.py"}, "bad",
    ], "auto_fixed": [None, {"filename": "a.py"}]})
    assert len(manager.get_auto_plugin_errors()) == 2
    assert len(manager.get_auto_plugin_errors("a.py")) == 1
    assert manager.get_auto_fixes() == [{"filename": "a.py"}]
    _write_json(manager._auto_errors_file, {"errors": [{"error": "missing filename"}]})
    assert manager.get_auto_plugin_errors() == [{"error": "missing filename"}]
    assert manager.get_auto_plugin_errors("a.py") == []


def test_unload_and_activate_ignore_bad_registry_rows(tmp_path):
    manager = _manager(tmp_path)
    _write_json(manager._auto_registry_file, {"plugins": [None, {"filename": "a.py"}]})
    assert manager.unload_auto_plugin("a.py")["success"] is True
    saved = json.loads(_path(manager._auto_registry_file).read_text(encoding="utf-8"))
    assert saved["plugins"] == []

    _write_json(manager._auto_registry_file, {"plugins": [None, {"filename": "a.py", "is_active": False}]})
    assert manager.activate_auto_plugin("a.py")["success"] is True
    saved = json.loads(_path(manager._auto_registry_file).read_text(encoding="utf-8"))
    assert saved["plugins"][0]["is_active"] is True


def test_corrupt_auto_registry_is_not_silently_replaced_by_empty(tmp_path):
    manager = _manager(tmp_path)
    _path(manager._auto_registry_file).write_text("{broken", encoding="utf-8")
    registry = manager._load_auto_registry()
    assert registry["plugins"] == []
    assert registry.get("corrupt") is True
    assert manager.scan_auto_plugins() == {
        "success": False, "message": "自动插件注册表损坏，已停止扫描以免覆盖"
    }
    assert _path(manager._auto_registry_file).read_text(encoding="utf-8") == "{broken"


def test_scan_invalid_plugin_records_validation_message_and_attempts_fix(tmp_path, monkeypatch):
    manager = _manager(tmp_path)
    Path(manager.auto_plugins_dir).mkdir(parents=True, exist_ok=True)
    (Path(manager.auto_plugins_dir) / "bad.py").write_text("def broken(:\n", encoding="utf-8")
    fixed = []
    def fake_fix(_path: str, error: str) -> dict[str, Any]:
        fixed.append(error)
        return {"success": True}

    monkeypatch.setattr(manager, "_auto_fix_plugin_file", fake_fix)

    result = manager.scan_auto_plugins()
    assert result["success"] is True
    assert result["errors"] == 1
    assert fixed
    assert "语法错误" in fixed[0]
    errors = json.loads(_path(manager._auto_errors_file).read_text(encoding="utf-8"))["errors"]
    assert len(errors) == 1
    assert "语法错误" in errors[0]["error"]


def test_corrupt_registry_blocks_all_mutation_and_delete(tmp_path):
    manager = _manager(tmp_path)
    Path(manager.auto_plugins_dir).mkdir(parents=True, exist_ok=True)
    plugin_file = Path(manager.auto_plugins_dir) / "a.py"
    plugin_file.write_text("ORIGINAL", encoding="utf-8")
    _path(manager._auto_registry_file).write_text("{broken", encoding="utf-8")

    for result in (
        manager.unload_auto_plugin("a.py"),
        manager.deactivate_auto_plugin("a.py"),
        manager.activate_auto_plugin("a.py"),
        manager.delete_auto_plugin("a.py"),
        manager.update_auto_plugin("a.py", "CHANGED"),
    ):
        assert result["success"] is False
    assert plugin_file.read_text(encoding="utf-8") == "ORIGINAL"
    assert _path(manager._auto_registry_file).read_text(encoding="utf-8") == "{broken"


def test_register_auto_to_main_skips_bad_capability_rows(tmp_path):
    manager = _manager(tmp_path)

    class AutoPlugin(Plugin):
        def get_capabilities(self):
            return [None, 4, {"action": ""}, {"action": "auto.ok"}]

    plugin_class = AutoPlugin

    class Module:
        AutoPlugin = plugin_class

    manager._register_auto_to_main(Module, "auto_demo.py")
    assert manager.action_registry == {"auto.ok": "auto_demo"}
    assert "auto_demo" in manager.plugin_instances
