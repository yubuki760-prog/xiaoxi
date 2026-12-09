"""当前方向雷达必须参与本轮 LLM 与本地规划决策。"""
from __future__ import annotations

import json

from core.ai_self_upgrade_engine import (
    AISelfUpgradeEngine,
    UpgradeContext,
    _run_load_previous_strategy,
)
from core.self_awareness_profile import SelfAwarenessProfile
from core.self_engine_direction_radar import SelfEngineDirectionRadar

RADAR = {
    "method": "test_radar",
    "focus": {
        "id": "safety_validation",
        "title": "安全验证、回滚与运行检测",
        "score": 90,
        "evidence": ["真实失败证据-XYZ"],
        "recommended_actions": ["先备份再应用补丁"],
    },
    "directions": [{"id": "safety_validation", "score": 90}],
}


def _context(tmp_path) -> UpgradeContext:
    return UpgradeContext(
        project_root=str(tmp_path),
        maintenance_report={},
        recent_logs="",
        web_knowledge=[],
        self_awareness={},
        user_requirement="修复升级链路",
        direction_radar=RADAR,
    )


def test_current_radar_is_injected_into_llm_prompt(tmp_path, monkeypatch):
    engine = object.__new__(AISelfUpgradeEngine)
    engine.log_callback = None

    def fake_template(name, default):
        return default

    monkeypatch.setattr(engine, "_load_prompt_template", fake_template)
    captured = {}

    def fake_call(messages, **kwargs):
        assert kwargs["enforce_json"] is True
        captured["prompt"] = messages[-1]["content"]
        return {"success": True, "content": {"summary": "ok", "patches": []}}

    monkeypatch.setattr("core.llm_utils.call_ollama_json", fake_call)

    result = engine._default_llm_advisor(_context(tmp_path))

    assert result["summary"] == "ok", result.get("error")
    assert "本轮升级方向雷达" in captured["prompt"]
    assert "真实失败证据-XYZ" in captured["prompt"]
    assert "先备份再应用补丁" in captured["prompt"]


def test_fallback_plan_carries_current_direction_focus(tmp_path, monkeypatch):
    engine = object.__new__(AISelfUpgradeEngine)
    engine.project_root = tmp_path
    engine.log_callback = None
    engine._current_user_requirement = "修复升级链路"
    engine._current_direction_radar = RADAR
    monkeypatch.setattr(engine, "_build_self_awareness", dict)

    plan = engine._fallback_flexible_plan("offline")

    assert plan["direction_focus"]["id"] == "safety_validation"
    assert plan["direction_radar_method"] == "test_radar"
    assert plan["direction_focus"]["evidence"] == ["真实失败证据-XYZ"]


def test_previous_strategy_handles_non_object_json(tmp_path):
    engine = object.__new__(AISelfUpgradeEngine)
    engine.project_root = tmp_path
    engine.log_callback = None
    strategy = tmp_path / "data" / "self_awareness" / "self_engine_strategy.json"
    strategy.parent.mkdir(parents=True)
    strategy.write_text(json.dumps([]), encoding="utf-8")

    assert _run_load_previous_strategy(engine) == ""


def test_profile_loads_workflow_rules_for_radar(tmp_path, monkeypatch):
    profile = SelfAwarenessProfile(tmp_path)
    monkeypatch.setattr(profile, "_scan_cross_platform_files", list)
    monkeypatch.setattr(profile, "_analyze_all_code_metrics", dict)
    monkeypatch.setattr(profile, "_analyze_evolution_paths", lambda files: [])
    monkeypatch.setattr(profile, "_build_capability_relationships", list)
    monkeypatch.setattr(profile, "_build_module_interactions", dict)
    monkeypatch.setattr(profile, "_assess_self_cognition_depth", lambda: 0.5)
    rules_path = tmp_path / "data" / "self_awareness" / "workflow_rules.json"
    rules_path.parent.mkdir(parents=True)
    rules_path.write_text(json.dumps({
        "engine_upgrade_steps": [{"id": "self_engine_direction_radar_first"}]
    }), encoding="utf-8")

    awareness = profile.build()
    direction = SelfEngineDirectionRadar()._engine_strategy("架构升级", awareness)

    assert awareness["workflow_rules"]["engine_upgrade_steps"]
    assert "现有自我认知缺少 engine_upgrade_steps" not in direction["evidence"]
