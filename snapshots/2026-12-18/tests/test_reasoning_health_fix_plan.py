# -*- coding: utf-8 -*-
"""
健康检查修复方案回路断链（红相目标）

断点：ai_controller_helpers.py:1142 与 health_check.py:898 用 hasattr 探测
    reasoning_engine.generate_health_check_fix_plan —— ReasoningEngine
    从未定义该方法 → 守卫恒 False → fix_plan 恒 {}，"AI 生成修复方案"
    回路饿死。

真实契约（两处调用方共同期望）：
    generate_health_check_fix_plan(task_id, current_chapter, check_result) -> dict
    check_result: {"success", "errors":[{type,message}], "warnings":[{type,message}]}
    返回: {"generated_at", "actions":[{priority, dimension, issue_type,
           description, suggestion, auto_fixable}]}
    （health_check._generate_fix_plan 以 setdefault("actions", []) 追加同形状条目）
"""
import inspect

from core.reasoning_engine import ReasoningEngine


class _FakeModel:
    """捕获 prompt 的 _call_model 替身（模拟 LLM 正常返回 JSON）"""

    def __init__(self, response):
        self._response = response
        self.prompts = []

    def __call__(self, prompt, require_json=True):
        self.prompts.append(prompt)
        return self._response


def _engine(response=None):
    engine = ReasoningEngine(log_callback=lambda m, **kw: None)
    fake = _FakeModel(response or {
        "actions": [
            {
                "priority": "high",
                "dimension": "plot",
                "issue_type": "outline_missing",
                "description": "大纲缺失",
                "suggestion": "重建大纲并校验章节映射",
                "auto_fixable": True,
            },
        ],
    })
    engine._call_model = fake
    return engine, fake


def _check_result():
    return {
        "success": False,
        "errors": [{"type": "outline_missing", "message": "第3章缺少大纲映射"}],
        "warnings": [{"type": "character_state_mismatch", "message": "林晚秋状态漂移"}],
    }


def test_generate_health_check_fix_plan_exists_with_contract_shape():
    """方法必须真实存在并产出契约形状的修复方案"""
    engine, _fake = _engine()

    plan = engine.generate_health_check_fix_plan("task_1", 3, _check_result())

    assert isinstance(plan, dict)
    assert "actions" in plan, "修复方案必须带 actions 列表"
    assert isinstance(plan["actions"], list) and plan["actions"], \
        "有问题时必须产出至少一条修复动作（空方案=回路饿死）"
    action = plan["actions"][0]
    for key in ("priority", "dimension", "issue_type",
                "description", "suggestion", "auto_fixable"):
        assert key in action, f"修复动作必须含契约键 {key}"
    assert "generated_at" in plan


def test_fix_plan_prompt_includes_health_check_findings():
    """AI 必须拿到真实健康检查结果（禁空模板 prompt）"""
    engine, fake = _engine()

    engine.generate_health_check_fix_plan("task_1", 3, _check_result())

    assert fake.prompts, "必须调用 LLM 生成修复方案"
    prompt = fake.prompts[0]
    assert "第3章缺少大纲映射" in prompt, "错误文本必须进 prompt"
    assert "林晚秋状态漂移" in prompt, "警告文本必须进 prompt"
    assert "task_1" in prompt and "3" in prompt, "任务/章节信息必须进 prompt"


def test_reasoning_engine_defines_fix_plan_method():
    """源码级护栏：契约方法必须真实定义于 ReasoningEngine"""
    assert inspect.isfunction(
        getattr(ReasoningEngine, "generate_health_check_fix_plan", None)
    ), "ReasoningEngine 必须定义 generate_health_check_fix_plan（禁调用侧臆造名）"
