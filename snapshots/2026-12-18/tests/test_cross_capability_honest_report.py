"""跨能力编排只能声称已记录的动作，不能把计划/开关写成真实升级。"""
from __future__ import annotations

import json

from core.cross_capability_orchestrator import CrossCapabilityOrchestrator


def test_engine_upgrade_reports_link_recorded_not_ability_upgraded(tmp_path):
    orchestrator = CrossCapabilityOrchestrator(tmp_path)

    result = orchestrator.engine_upgrade_learning("增强学习")

    assert result["upgraded_learning_ability"] is False
    assert result["link_recorded"] is True
    assert result["execution_status"] == "recorded_only"
    assert "未执行" in result["message"]
    target = tmp_path / "data/self_engine_center/records/cross_capability_links.json"
    assert json.loads(target.read_text(encoding="utf-8"))["history"]


def test_solve_problem_does_not_fabricate_enabled_switches_or_solution(tmp_path):
    result = CrossCapabilityOrchestrator(tmp_path).solve_problem("小说章节连贯性")

    assert result["execution_status"] == "plan_recorded"
    assert result["runtime_switches"] == {
        "enable_self_learning": False,
        "enable_problem_solving_learning": False,
        "enable_requirement_routing": False,
        "enable_learning_upgrades_engine": False,
    }
    assert all(value is False for value in result["runtime_switches"].values())
    assert "计划" in result["solution"] or "尚未执行" in result["solution"]
