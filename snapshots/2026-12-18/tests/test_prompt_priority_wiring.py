"""GI-10490a：PromptPriorityManager 接入章节 Prompt 唯一组装路径（保守默认）。

保守语义：task_plan.prompt_token_budget 未配置/非正整数 → 原样返回（逐字节等价）；
超预算才按 P0 永不砍 / P1 优先 / P2 先砍取舍，保留块维持原顺序；异常回落完整 prompt。
"""
from __future__ import annotations

import pytest

from core.chapter_prompt_assembly_mixin import ChapterPromptAssemblyMixin
from core.prompt_priority_manager import (
    PromptPriorityManager,
    PromptTier,
    priority_trimmed_prompt_parts,
    tier_for_prompt_part,
)
from core.safe_utils import estimate_tokens


class _Host(ChapterPromptAssemblyMixin):
    def __init__(self):
        self.logs: list = []

    def _bcp_opening_iron_rules(self, chapter_num, prompt_parts):
        prompt_parts.append("【开篇铁律】短钩子先行，禁止解释性开头。")

    def _bcp_opening_guidance(self, chapter_num, task_plan, prompt_parts):
        prompt_parts.append("【开篇指导】以冲突开场并留存钩子。")

    def _bcp_writing_context_contract(self, context, prompt_parts):
        prompt_parts.append("【写作契约】叙事视角保持一致。")

    def _bcp_character_state(self, context, chapter_num, prompt_parts):
        prompt_parts.append("【角色状态】沈砚秋当前情绪与目标。")

    def _bcp_world_constraints(self, context, genre, style, words_per_chapter, prompt_parts):
        prompt_parts.append("【世界观与设定】算法熵增税规则。")

    def _bcp_project_guidance(self, task_plan, genre, prompt_parts, chapter_num=None):
        prompt_parts.append("【项目指导】作者偏好说明。")

    def _bcp_narrative_contract(self, chapter_num, task_plan, context, chapter_outline, prompt_parts):
        prompt_parts.append("【叙事契约】本章弧线要求。")

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def _collect_memory_state(self, context, chapter_num):
        return {"facts": []}


def _build(task_plan_extra=None):
    task_plan = {"genre": "悬疑", "words_per_chapter": 2500}
    task_plan.update(task_plan_extra or {})
    host = _Host()
    prompt = host._build_chapter_prompt(
        1,
        task_plan,
        {"world_setting": "", "world_data": {}},
        None,
        {"summary": "义肢记忆线索", "title": "第一章"},
    )
    return prompt, host


# ---------- 真实入口：_build_chapter_prompt（chapter_generator 生产路径） ----------

def test_entry_without_budget_keeps_all_blocks_and_order():
    prompt, _host = _build()
    for marker in (
        "【开篇铁律】",
        "【本章核心大纲】",
        "【前情提要】",
        "【角色状态】",
        "【世界观与设定】",
        "请直接输出第1章",
    ):
        assert marker in prompt
    assert (
        prompt.index("【开篇铁律】")
        < prompt.index("【本章核心大纲】")
        < prompt.index("【前情提要】")
        < prompt.index("请直接输出第1章")
    )


def test_entry_without_budget_is_byte_identical_to_passthrough(monkeypatch):
    baseline, _ = _build()

    def _passthrough(parts, **kwargs):
        return list(parts)

    monkeypatch.setattr(
        "core.prompt_priority_manager.priority_trimmed_prompt_parts", _passthrough
    )
    prompt, _host = _build()
    assert prompt == baseline


def test_entry_over_budget_keeps_p0_cuts_reference_and_warns():
    # token_budget=3005 → input_budget≈5 tokens：只剩强制保留的 P0 核心锚点
    prompt, host = _build({"prompt_token_budget": 3005})
    assert "【开篇铁律】" in prompt
    assert "【本章核心大纲】" in prompt
    assert "请直接输出第1章" in prompt
    assert "【前情提要】" not in prompt
    assert "【角色状态】" not in prompt
    assert "【世界观与设定】" not in prompt
    assert "【叙事契约】" not in prompt
    # 保留块维持原顺序
    assert (
        prompt.index("【开篇铁律】")
        < prompt.index("【本章核心大纲】")
        < prompt.index("请直接输出第1章")
    )
    assert any("Prompt优先级" in str(msg) and level == "WARN" for level, msg in host.logs)


def test_helper_exception_falls_back_to_original_parts(monkeypatch):
    parts = ["【开篇铁律】x", "【前情提要】y", "收尾"]

    class _BadManager:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("manager boom")

    monkeypatch.setattr("core.prompt_priority_manager.PromptPriorityManager", _BadManager)
    logs: list = []
    result = priority_trimmed_prompt_parts(
        parts, token_budget=3005, log=lambda msg, level="INFO": logs.append((level, msg))
    )
    assert result == parts
    assert any(level == "WARN" for level, _ in logs)


# ---------- 优先级冲突：select_tags / 分级 ----------

def test_select_tags_conflict_cuts_p2_first_keeps_p0_never_cut():
    manager = PromptPriorityManager(genre="通用", chapter_num=1)
    p0 = "核心锚点" * 60  # ≈160 tokens
    p1_strong = "质量块强" * 60
    p1_weak = "质量块弱" * 60
    p2 = "参考数据块" * 60
    manager.add_block(PromptTier.P0_CORE, "a0", p0)
    manager.add_block(PromptTier.P1_QUALITY, "b1", p1_weak, weight=0.2)
    manager.add_block(PromptTier.P1_QUALITY, "b2", p1_strong, weight=0.9)
    manager.add_block(PromptTier.P2_REFERENCE, "c1", p2, weight=0.9)

    # 预算只够 P0 + 一个 P1：P2 先砍，P1 保留权重高者，P0 无条件保留
    room = estimate_tokens(p0) + estimate_tokens(p1_strong) + 10
    kept = manager.select_tags(token_budget=room, output_tokens_needed=0)
    assert "a0" in kept
    assert "b2" in kept
    assert "b1" not in kept
    assert "c1" not in kept

    # 零预算：P0 仍全保留（核心锚点绝不砍）
    kept_zero = manager.select_tags(token_budget=0, output_tokens_needed=0)
    assert kept_zero == ["a0"]


def test_select_tags_keeps_everything_when_budget_sufficient():
    manager = PromptPriorityManager(genre="通用", chapter_num=1)
    manager.add_block(PromptTier.P0_CORE, "a0", "核心锚点")
    manager.add_block(PromptTier.P1_QUALITY, "b1", "质量块")
    manager.add_block(PromptTier.P2_REFERENCE, "c1", "参考块")
    kept = manager.select_tags(token_budget=100000, output_tokens_needed=0)
    assert set(kept) == {"a0", "b1", "c1"}


def test_tier_classification_conservative_defaults():
    assert tier_for_prompt_part("【本章核心大纲】xxx") is PromptTier.P0_CORE
    assert tier_for_prompt_part("任何收尾") is PromptTier.P1_QUALITY
    assert tier_for_prompt_part("任何收尾", is_last=True) is PromptTier.P0_CORE
    assert tier_for_prompt_part("请直接输出第3章完整正文") is PromptTier.P0_CORE
    assert tier_for_prompt_part("【前情提要】上一章……") is PromptTier.P2_REFERENCE
    assert tier_for_prompt_part("【角色状态】……") is PromptTier.P2_REFERENCE
    assert tier_for_prompt_part("【世界观与设定】……") is PromptTier.P2_REFERENCE
    assert tier_for_prompt_part("【叙事契约】……") is PromptTier.P1_QUALITY
    assert tier_for_prompt_part("未识别的普通块") is PromptTier.P1_QUALITY


def test_helper_passthrough_when_budget_missing_or_invalid():
    parts = ["【开篇铁律】x", "【前情提要】y", "收尾"]
    for bad in (None, 0, -5, "abc", True, 3.5):
        assert priority_trimmed_prompt_parts(parts, token_budget=bad) == parts


def test_helper_keeps_blank_parts_and_original_order():
    parts = ["【开篇铁律】x", "", "【前情提要】" + "参考" * 200, "收尾指令"]
    result = priority_trimmed_prompt_parts(parts, token_budget=3005, output_tokens_needed=3000)
    assert result[0] == "【开篇铁律】x"
    assert result[-1] == "收尾指令"
    assert "" in result  # 空块不参与取舍、不丢失
    assert "【前情提要】" + "参考" * 200 not in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
