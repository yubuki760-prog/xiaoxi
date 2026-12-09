# -*- coding: utf-8 -*-
"""D18 回归：未知题材的卷纲兜底不得串题材（玄幻内容不得注入都市/悬疑等）。

实测（2026-12-02）：都市悬疑工程回退卷纲出现「觉醒能力 / 能力者 / 隐藏世界」等玄幻设定，
污染大纲与写作 prompt。兜底只允许给「题材中性的结构骨架」，题材专属内容须由 LLM 生成。
"""
import json

from core.project_creation_quality_enhancer import (
    _get_fallback_factions,
    _get_fallback_titles,
    _get_fallback_volume_plan,
)

_FANTASY_MARKERS = ("觉醒能力", "能力者", "修炼", "灵力", "隐藏世界", "势力")


def test_urban_suspense_fallback_has_no_fantasy_content():
    plan = _get_fallback_volume_plan(2, "都市悬疑")
    text = json.dumps(plan, ensure_ascii=False)
    for marker in _FANTASY_MARKERS:
        assert marker not in text, f"都市悬疑兜底卷纲不得包含玄幻标记词: {marker}"
    assert len(plan) >= 2


def test_wuxia_fallback_not_treated_as_fantasy():
    """武侠是低武江湖，不得套用「觉醒能力/隐藏世界」骨架。"""
    plan = _get_fallback_volume_plan(2, "武侠")
    text = json.dumps(plan, ensure_ascii=False)
    assert "觉醒能力" not in text
    assert "隐藏世界" not in text


def test_fantasy_genre_keeps_fantasy_fallback():
    plan = _get_fallback_volume_plan(2, "玄幻修仙")
    assert len(plan) >= 2
    assert "觉醒能力" in json.dumps(plan, ensure_ascii=False)


def test_factions_fallback_is_genre_neutral_for_non_fantasy():
    factions = _get_fallback_factions(3, "都市悬疑")
    text = json.dumps(factions, ensure_ascii=False)
    assert "能力者" not in text
    assert len(factions) == 3


def test_factions_fallback_keeps_ability_set_for_fantasy():
    factions = _get_fallback_factions(3, "玄幻")
    assert "能力者" in json.dumps(factions, ensure_ascii=False)


def test_titles_fallback_covers_common_genres_and_neutral_default():
    assert _get_fallback_titles("言情", {"言情": ["春日迟迟"]}, ["归途"]) == ["春日迟迟"]
    # 未覆盖题材 → 题材中性默认值，不得出现玄幻/套路词
    default_case = _get_fallback_titles("职场逆袭", {}, ["归途", "长夜"])
    assert default_case == ["归途", "长夜"]
