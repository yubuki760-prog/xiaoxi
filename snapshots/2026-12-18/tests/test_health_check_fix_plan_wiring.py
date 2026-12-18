# -*- coding: utf-8 -*-
"""守卫验证（#4）：generate_health_check_fix_plan 接通确认。

health_check._generate_fix_plan 与 ai_controller_helpers 健康检查均通过
hasattr 守卫调用 ReasoningEngine.generate_health_check_fix_plan，契约名错配
会静默退化为纯规则修复。本文件固化：
1. 守卫真实接通（不静默跳过）；
2. 两侧调用名与方法签名一致（防改名漂移）；
3. LLM 异常不中断健康检查（错误边界保留规则修复）。
"""
import inspect

import core.ai_controller_helpers as ach
import core.health_check as hc
import core.reasoning_engine as re_mod


class _StubReasoningEngine:
    """记录调用并返回标记修复方案的桩引擎。"""

    def __init__(self, plan=None, raise_error=False):
        self.calls = []
        self._plan = plan or {
            "generated_at": "2026-01-01T00:00:00",
            "actions": [{"priority": "high", "issue_type": "stub", "suggestion": "stub-fix"}],
        }
        self._raise_error = raise_error

    def generate_health_check_fix_plan(self, task_id, current_chapter, check_result):
        self.calls.append((task_id, current_chapter, check_result))
        if self._raise_error:
            raise RuntimeError("LLM 服务不可用")
        return dict(self._plan)


class _StubController:
    def __init__(self, engine):
        self.reasoning_engine = engine

    def _log(self, *args, **kwargs):
        pass


def _critical_dimension():
    issue = hc.HealthIssue(
        dimension="plot",
        severity="critical",
        type="plot_hole",
        message="情节断裂",
        suggestion="补充过渡",
        auto_fixable=False,
    )
    return hc.HealthDimensionResult(dimension="plot", status="critical", score=20.0, issues=[issue])


def test_health_check_guard_actually_connects_reasoning_engine():
    """hasattr 守卫必须真实接通 ReasoningEngine，而非静默走纯规则路径。"""
    engine = _StubReasoningEngine()
    checker = hc.HealthChecker(_StubController(engine))

    fix_plan = checker._generate_fix_plan("task-1", 3, [_critical_dimension()])

    assert engine.calls, (
        "health_check._generate_fix_plan 的 hasattr 守卫未接通 "
        "ReasoningEngine.generate_health_check_fix_plan，退化为纯规则修复（#4 接入缺失）"
    )
    task_id, chapter, legacy_result = engine.calls[0]
    assert task_id == "task-1" and chapter == 3, "调用参数必须原样传递 task_id/current_chapter"
    assert legacy_result["errors"] and legacy_result["errors"][0]["type"] == "plot_hole", (
        "critical 问题必须映射进 legacy_result.errors"
    )
    assert fix_plan.get("actions"), "返回值必须携带引擎生成的 actions 修复方案"


def test_fix_plan_contract_names_consistent_across_callers():
    """契约名/签名三处一致：定义侧 + 两个 hasattr 调用侧。"""
    method = getattr(re_mod.ReasoningEngine, "generate_health_check_fix_plan", None)
    assert method is not None, "ReasoningEngine 必须定义 generate_health_check_fix_plan"
    params = list(inspect.signature(method).parameters)
    assert params == ["self", "task_id", "current_chapter", "check_result"], (
        f"方法签名必须为 (task_id, current_chapter, check_result)，实际 {params}"
    )

    hc_src = inspect.getsource(hc.HealthChecker._generate_fix_plan)
    assert 'hasattr(reasoning_engine, "generate_health_check_fix_plan")' in hc_src, (
        "health_check 守卫方法名必须与定义侧一致"
    )
    ach_src = inspect.getsource(ach)
    assert "hasattr(self.reasoning_engine, 'generate_health_check_fix_plan')" in ach_src, (
        "ai_controller_helpers 守卫方法名必须与定义侧一致"
    )
    assert "self.reasoning_engine.generate_health_check_fix_plan(task_id, current_chapter, check_result)" in ach_src, (
        "ai_controller_helpers 调用必须按契约传三参"
    )


def test_llm_exception_does_not_break_health_check():
    """引擎异常必须被吞掉并保留规则修复（错误边界契约）。"""
    engine = _StubReasoningEngine(raise_error=True)
    checker = hc.HealthChecker(_StubController(engine))

    fix_plan = checker._generate_fix_plan("task-2", 5, [_critical_dimension()])

    assert isinstance(fix_plan, dict), "异常不得中断 _generate_fix_plan"
    assert fix_plan.get("generated_at"), "异常后仍须返回规则兜底修复计划骨架"
