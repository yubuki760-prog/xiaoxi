# -*- coding: utf-8 -*-
"""T1 回归：通用底线铁律唯一事实源（core/universal_bottom_lines.py）契约。

背景：底线铁律曾散落多套措辞（ai_controller 5 条 / chapter_generator 2 条 /
模板四条），改一处漏三处。T1 收敛为唯一源，生成侧 prompt 一律引用，
禁止再各自复述（防止措辞漂移与"新增不删旧"膨胀）。
"""
from pathlib import Path

from core.universal_bottom_lines import (
    BOTTOM_LINES_TITLE,
    UNIVERSAL_BOTTOM_LINES,
    build_bottom_lines_block,
)

_ROOT = Path(__file__).resolve().parent.parent


def test_bottom_lines_unique_nonempty_and_no_default_aesthetic_commands():
    # 2026-12-06：删除默认文风禁令，只保留输出契约和必要的设定释放边界。
    assert len(set(UNIVERSAL_BOTTOM_LINES)) == len(UNIVERSAL_BOTTOM_LINES)
    assert all(isinstance(line, str) and line.strip() for line in UNIVERSAL_BOTTOM_LINES)
    joined = "\n".join(UNIVERSAL_BOTTOM_LINES)
    assert "禁 AI 写作套话" not in joined
    assert "不总结、不说教" not in joined
    assert "宁精炼勿注水" not in joined
    assert "第一段就要有事件或悬念" not in joined


def test_block_contains_title_and_every_line():
    block = build_bottom_lines_block()
    assert block.startswith(BOTTOM_LINES_TITLE)
    for line in UNIVERSAL_BOTTOM_LINES:
        assert f"- {line}" in block


def test_chapter_prompt_removed_default_ai_blacklist():
    from core.chapter_generator import ChapterGenerator

    generator = ChapterGenerator()
    prompt = generator._build_chapter_prompt(
        chapter_num=50,
        task_plan={"genre": "都市", "style": "自然流畅", "words_per_chapter": 2000},
        context={},
        chapter_outline={"summary": "角色调查线索"},
    )
    assert "AI 写作痕迹负面清单" not in prompt
    assert "必须严格模仿" not in prompt
    assert "多用动词和名词，少用无意义形容词" not in prompt
    assert "每一句话都要推进情节" not in prompt


def test_chapter_generator_references_unique_source():
    import inspect

    from core.chapter_generator import ChapterGenerator

    prompt_module = inspect.getmodule(ChapterGenerator._build_chapter_prompt)
    src = inspect.getsource(prompt_module)
    assert "from .universal_bottom_lines import" in src
    assert "RULE_ON_DEMAND_SETTING" in src
    # 防回退：旧的内联复述不得回归（唯一源之外出现即违约定）
    assert "禁止开篇或单章内大段倾倒设定" not in src
