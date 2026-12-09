"""自升级运行时规则合并的回归测试。"""
from __future__ import annotations

import json

from core.ai_self_upgrade_engine import AISelfUpgradeEngine
from core.flexible_upgrade_planner import FlexibleUpgradePlanner


def _engine(tmp_path) -> AISelfUpgradeEngine:
    engine = AISelfUpgradeEngine.__new__(AISelfUpgradeEngine)
    engine.project_root = tmp_path
    engine.log_callback = None
    return engine


def test_engine_upgrade_steps_merge_by_id_instead_of_replacing(tmp_path):
    target = tmp_path / "workflow_rules.json"
    target.write_text(json.dumps({
        "engine_upgrade_steps": [
            {"id": "keep_me", "enabled": True},
            {"id": "refresh_me", "enabled": False},
        ]
    }), encoding="utf-8")
    patch = {"content": {"engine_upgrade_steps": [
        {"id": "refresh_me", "enabled": True},
        {"id": "new_step", "enabled": True},
    ]}}

    result = _engine(tmp_path)._apply_merge_json_patch(patch, target)

    assert result["success"] is True
    steps = json.loads(target.read_text(encoding="utf-8"))["engine_upgrade_steps"]
    assert [step["id"] for step in steps] == ["keep_me", "refresh_me", "new_step"]
    assert steps[1]["enabled"] is True


def test_all_known_step_collections_keep_existing_entries(tmp_path):
    target = tmp_path / "workflow_rules.json"
    groups = ("writing_steps", "diagnostic_steps", "upgrade_steps")
    target.write_text(json.dumps({
        group: [{"id": f"old_{group}"}] for group in groups
    }), encoding="utf-8")
    patch = {"content": {
        group: [{"id": f"new_{group}"}] for group in groups
    }}

    _engine(tmp_path)._apply_merge_json_patch(patch, target)

    data = json.loads(target.read_text(encoding="utf-8"))
    for group in groups:
        assert [step["id"] for step in data[group]] == [f"old_{group}", f"new_{group}"]


def test_flexible_planner_engine_steps_survive_real_merge(tmp_path):
    target = tmp_path / "workflow_rules.json"
    target.write_text(json.dumps({}), encoding="utf-8")
    plan = FlexibleUpgradePlanner(tmp_path).plan("执行自引擎架构升级，先明确方向")

    result = _engine(tmp_path)._apply_merge_json_patch(plan["patches"][0], target)

    assert result["success"] is True
    steps = json.loads(target.read_text(encoding="utf-8"))["engine_upgrade_steps"]
    assert {step["id"] for step in steps} == {
        "self_engine_direction_radar_first", "self_engine_strategy_memory"
    }


def test_non_object_existing_json_is_backed_up_before_merge(tmp_path):
    engine = _engine(tmp_path)
    engine.project_root = tmp_path
    target = tmp_path / "workflow_rules.json"
    target.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")

    result = engine._apply_merge_json_patch(
        {"content": {"engine_upgrade_steps": [{"id": "new"}]}}, target
    )

    assert result["success"] is True
    backups = list((tmp_path / "backups" / "ai_self_upgrade").glob("*.bak"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8")) == ["not", "an", "object"]
    assert json.loads(target.read_text(encoding="utf-8"))["engine_upgrade_steps"][0]["id"] == "new"
