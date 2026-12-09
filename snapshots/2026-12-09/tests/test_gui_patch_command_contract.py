"""旧学习补丁命令必须映射到真实 GUI 快捷执行器。"""
from __future__ import annotations

from core.gui_quick_actions import GUIQuickActionRegistry, run_latest_quick_action


class _FakePatchInterface:
    def __init__(self, project_root=None):
        self.project_root = project_root

    def actions_for(self, target, patch_type):
        assert target == "main_gui.quick_actions"
        assert patch_type == "gui_button"
        return [
            {"key": "idle_learning_report", "label": "空闲学习报告", "command": "open_idle_learning_report"},
            {"key": "requirement_upgrade_patch", "label": "需求升级补丁", "command": "open_patch_center"},
            {"key": "unknown_old", "label": "未知旧命令", "command": "legacy_unknown"},
        ]


def test_legacy_commands_map_to_supported_actions(monkeypatch):
    monkeypatch.setattr("core.learning_patch_interface.LearningPatchInterface", _FakePatchInterface)

    registry = GUIQuickActionRegistry()
    actions = {item["key"]: item for item in registry.available_actions(gui=object())}

    idle = actions["idle_learning_report"]
    patches = actions["requirement_upgrade_patch"]
    unknown = actions["unknown_old"]
    assert (idle["action"], idle["target"]) == ("latest_capability", "idle_learning_report")
    assert (patches["action"], patches["target"]) == ("latest_capability", "requirement_upgrade_patch")
    assert unknown["available"] == "false"
    assert "legacy_unknown" in unknown["unavailable_reason"]


def test_patch_center_action_returns_real_patch_records(tmp_path):
    result = run_latest_quick_action("requirement_upgrade_patch", tmp_path)

    assert result["success"] is True
    assert result["data"]["patch_count"] == 0
    assert result["data"]["patches"] == []
