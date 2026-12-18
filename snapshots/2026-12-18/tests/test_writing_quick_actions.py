"""快捷动作运行时契约与维护修复确认。"""
from __future__ import annotations

from types import SimpleNamespace

from core.gui_quick_actions import GUIQuickActionRegistry


def test_missing_gui_method_is_explicitly_unavailable():
    registry = GUIQuickActionRegistry()
    actions = {item["key"]: item for item in registry.available_actions(SimpleNamespace())}
    video = actions["video_learning"]
    assert video["available"] == "false"
    assert "_start_video_watching_window" in video["unavailable_reason"]


def test_existing_gui_method_is_available():
    class Gui:
        def _start_video_watching_window(self):
            return None

    actions = {item["key"]: item for item in GUIQuickActionRegistry().available_actions(Gui())}
    assert actions["video_learning"]["available"] == "true"


def test_maintenance_centers_default_to_scan_only(tmp_path, monkeypatch):
    import core.system_health_upgrader as health

    calls = []

    class Health:
        def __init__(self, root):
            pass

        def run(self, *, auto_fix):
            calls.append(auto_fix)
            return {"success": True, "risk_level": "low", "summary": {}}

    monkeypatch.setattr(health, "SystemHealthUpgrader", Health)
    from core.gui_quick_actions import run_latest_quick_action

    result = run_latest_quick_action("system_health", tmp_path)
    assert result["success"] is True
    assert calls == [False]
    run_latest_quick_action("system_health", tmp_path, auto_fix=True)
    assert calls == [False, True]
