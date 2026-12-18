"""章首/章末确定性参与度信号的已知误报回归；只评估文本，不替代语义评审。"""
from __future__ import annotations

from core.reader_engagement_simulator import (
    ReaderEngagementSimulator,
    _opening_excerpt,
    _hook_paragraphs,
)


def test_chapter_title_is_not_evaluated_as_opening_prose():
    paragraphs = _hook_paragraphs("第001章 水渍里的名字\n\n林默把卷宗摊开。\n\n他发现日期不对。")
    opening, first_line = _opening_excerpt(paragraphs)
    assert first_line == "林默把卷宗摊开。"
    assert "第001章" not in opening


def test_chapter_heading_without_space_is_still_excluded():
    paragraphs = _hook_paragraphs("第001章水渍里的名字\n\n正文第一句。")
    _, first_line = _opening_excerpt(paragraphs)
    assert first_line == "正文第一句。"


def test_concrete_approach_and_door_action_raise_closing_impact():
    simulator = ReaderEngagementSimulator()
    last_line = "门缝里的灯光晃了一下，有人伸手要把门推开。"
    score = simulator._analyze_last_line_impact(last_line)
    assert score >= 0.45


def test_plain_calm_ending_does_not_receive_action_bonus():
    simulator = ReaderEngagementSimulator()
    score = simulator._analyze_last_line_impact("他合上卷宗，关灯回家。")
    assert score == 0.25
