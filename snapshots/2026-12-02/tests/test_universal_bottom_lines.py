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


def test_bottom_lines_six_unique_nonempty():
    # 封顶 6 条：新增一条必须先删一条（设计红线）
    assert len(UNIVERSAL_BOTTOM_LINES) == 6
    assert len(set(UNIVERSAL_BOTTOM_LINES)) == 6
    assert all(isinstance(line, str) and line.strip() for line in UNIVERSAL_BOTTOM_LINES)


def test_block_contains_title_and_every_line():
    block = build_bottom_lines_block()
    assert block.startswith(BOTTOM_LINES_TITLE)
    for line in UNIVERSAL_BOTTOM_LINES:
        assert f"- {line}" in block


def test_ai_controller_chapter_prompt_uses_unique_source():
    from core.ai_controller import AIController

    prompt = AIController._build_chapter_prompt(object(), {}, {}, {}, 1)
    for line in UNIVERSAL_BOTTOM_LINES:
        assert line in prompt, "章节 prompt 必须引用唯一源底线，不得各自复述"


def test_chapter_generator_references_unique_source():
    src = (_ROOT / "core" / "chapter_generator.py").read_text(encoding="utf-8")
    assert "from .universal_bottom_lines import" in src
    assert "RULE_ON_DEMAND_SETTING" in src
    # 防回退：旧的内联复述不得回归（唯一源之外出现即违约定）
    assert "禁止开篇或单章内大段倾倒设定" not in src
