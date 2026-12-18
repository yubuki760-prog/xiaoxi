# tests/test_narrative_intent_fidelity.py
# §4-2 处置回归：叙事意图死字段保真 + 死代码清理契约。
# 覆盖：constraints/chapter_specific/narrative_pov 不再提取即丢（评估上下文消费全 8 字段）、
# 用户中途显式写指令 pov 回写 task_plan 保真生效+分歧告警、无任务时显式标注未生效不伪装、
# 写作约束/本章要求显式留痕、死链 _robust_extract_and_validate_spec 及孤儿 helper 清理、
# docstring 与真实消费链一致。
# 依据：test_output/§4-2_核实报告_两条spec提取链交汇点.md

from __future__ import annotations

import inspect
import types

from core.ai_controller import (
    AIController,
    _ask_ai_mount_narrative_intent,
    _chapter_eval_narrative_context,
)

_FULL_INTENT = {
    "emotional_tone": "压抑",
    "pacing": "紧凑",
    "narrative_focus": "悬疑推进",
    "style_direction": "冷硬简洁",
    "narrative_pov": "第一人称",
    "constraints": ["别写血腥"],
    "chapter_specific": "本章要雨夜场景",
    "original_intent_summary": "写一个破案章节",
}


# ---------- 死字段进评估上下文（提取即丢 → 评估参考标准） ----------

def test_eval_context_consumes_constraints_and_chapter_specific():
    host = types.SimpleNamespace(_current_narrative_intent=dict(_FULL_INTENT), _log=lambda *a, **k: None)
    out = _chapter_eval_narrative_context(host)
    assert "别写血腥" in out, "constraints 提取即丢：用户写作约束必须进评估上下文"
    assert "雨夜场景" in out, "chapter_specific 提取即丢：本章特殊要求必须进评估上下文"


def test_eval_context_consumes_narrative_pov():
    host = types.SimpleNamespace(_current_narrative_intent=dict(_FULL_INTENT), _log=lambda *a, **k: None)
    out = _chapter_eval_narrative_context(host)
    assert "第一人称" in out, "narrative_pov 提取即丢：用户视角指令必须进评估上下文"


# ---------- narrative_pov 回写 task_plan（保真生效 + 分歧告警） ----------

class _MountHost:
    def __init__(self, intent, task_id="t1", plan=None):
        self._current_narrative_intent = {}
        self._intent = intent
        self._task_id = task_id
        self._plan = dict(plan or {})
        self.logs: list[str] = []
        self.updates: list[tuple] = []
        self.task_planner = types.SimpleNamespace(update_plan=self._update_plan)

    def _log(self, msg, **kwargs):
        self.logs.append(str(msg))

    def _update_plan(self, task_id, updates):
        self.updates.append((task_id, updates))

    def _get_active_task_plan(self):
        return self._task_id, dict(self._plan)

    def _parse_narrative_intent(self, user_prompt, current_task_plan=None):
        return dict(self._intent)


def test_mount_writes_pov_back_on_divergence():
    """用户中途显式写指令 pov ≠ 工程设定 pov → 以用户为准回写 + 分歧告警。"""
    host = _MountHost(dict(_FULL_INTENT), plan={"narrative_pov": "第三人称"})
    _ask_ai_mount_narrative_intent(host, "这章用第一人称写", "chapter_writing")
    assert ("t1", {"narrative_pov": "第一人称"}) in host.updates, "写指令 pov 必须回写 task_plan 生效"
    assert any("分歧" in m for m in host.logs), "与工程设定分歧时必须告警留痕"


def test_mount_writes_pov_when_plan_has_none():
    host = _MountHost(dict(_FULL_INTENT), plan={})
    _ask_ai_mount_narrative_intent(host, "用第一人称写", "chapter_writing")
    assert ("t1", {"narrative_pov": "第一人称"}) in host.updates


def test_mount_no_task_marks_pov_not_applied():
    """无活跃任务计划时 pov 无法生效——必须显式标注未生效，禁伪装生效。"""
    host = _MountHost(dict(_FULL_INTENT), task_id="")
    _ask_ai_mount_narrative_intent(host, "用第一人称写", "chapter_writing")
    assert any(("未生效" in m or "仅作评估参考" in m) for m in host.logs), "pov 未生效必须显式标注"


# ---------- constraints/chapter_specific 显式留痕（禁静默丢） ----------

def test_mount_logs_constraints_explicitly():
    host = _MountHost(dict(_FULL_INTENT))
    _ask_ai_mount_narrative_intent(host, "这章别写血腥，要雨夜场景", "chapter_writing")
    assert any("写作约束" in m for m in host.logs), "constraints 必须显式留痕"
    assert any("本章" in m and "要求" in m for m in host.logs), "chapter_specific 必须显式留痕"


# ---------- 死代码清理契约（禁死兜底复发） ----------

def test_dead_spec_chain_removed():
    import core.ai_controller as mod
    assert not hasattr(mod.AIController, "_robust_extract_and_validate_spec"), "不可达死兜底必须清理"
    for _name in (
        "_spec_extract_call",
        "_spec_extract_merge_core",
        "_spec_extract_merge_lists",
        "_spec_extract_merge_identities",
        "_spec_extract_build_questions",
    ):
        assert not hasattr(mod, _name), f"孤儿 helper {_name} 应随死链一并清理"
    from core.project_creation_service import CreationApplicationService
    _src = inspect.getsource(CreationApplicationService.extract_spec)
    assert "_robust_extract" not in _src, "规格提取服务不得再挂不可达 elif 分支"
    # 活链锚点单源（:4902 消费）不许误删
    assert hasattr(mod, "_spec_anchor_word_count"), "_spec_anchor_word_count 为活链单源，必须保留"
    # 批1 问题1 纯合并策略契约保留：被 tests/test_demand_fidelity_spec_words.py 钉死
    # （双提取调用点随死链结构性移除，策略保留防 max() 放大回流）
    assert hasattr(mod, "_spec_extract_merge_numbers"), "_spec_extract_merge_numbers 为批1 合并策略契约，必须保留"


# ---------- docstring 与真实消费链一致 ----------

def test_parse_narrative_intent_docstring_truthful():
    doc = AIController._parse_narrative_intent.__doc__ or ""
    assert "供 chapter_generator 的生成管线使用" not in doc, "docstring 失实：叙事意图不进生成管线"
    assert "评估" in doc, "docstring 必须写明真实消费链（章节评估参考标准）"
