"""Prompt values are data, not a second round of template placeholders."""

from __future__ import annotations

from core.enhanced_outline_generator import EnhancedOutlineGenerator
from core.prompt_builder import PromptTemplate


def test_render_does_not_replace_placeholders_inside_values():
    tpl = PromptTemplate(
        name="嵌套占位",
        template="上下文：{context}\n用户：{input}",
    )
    context = "设定原文保留 {input} 与 {missing}"

    rendered = tpl.render(context=context, input="真实指令")

    assert rendered == f"上下文：{context}\n用户：真实指令"


def test_outline_prompt_keeps_task_plan_placeholders():
    task_plan = {
        "title": "标题含 {title} 占位样例",
        "genre": "玄幻",
        "characters": ["主角"],
        "core_conflict": "冲突文本保留 {context}",
        "constraints": {"must_keep": "{input}"},
    }

    prompt = EnhancedOutlineGenerator._render_outline_prompt(task_plan)

    assert "标题含 {title} 占位样例" in prompt
    assert "冲突文本保留 {context}" in prompt
    assert '"must_keep": "{input}"' in prompt
    assert "[错误：未找到模板" not in prompt
