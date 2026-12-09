# -*- coding: utf-8 -*-
"""B：人名锚（run10 R3 红线根因：两章主角各起新名，设定卡人名与正文互不引用）。

修复：章节约束 prompt 注入【人名锚】硬约束——已定人名（主角/配角/设定卡角色）必须沿用，
严禁同一角色换新名、新造重复职能人名。
"""
from core.chapter_generator import ChapterGenerator


class _FakeRepo:
    def __init__(self, cards):
        self._cards = cards

    def list_cards(self):
        return list(self._cards)

    def add_card(self, card):
        self._cards.append(card)


def _cg(cards=None) -> tuple:
    cg = object.__new__(ChapterGenerator)
    cg.log_callback = lambda *a, **k: None
    cg.project_id = "test_proj"
    cg._ai_controller_ref = None
    if cards is not None:
        repo = _FakeRepo(cards)
        cg._ghc_resolve_setting_repo = lambda: repo  # type: ignore[method-assign]
    return cg


class TestNameAnchor:
    def test_anchor_includes_character_cards_only(self):
        cg = _cg(cards=[
            {"name": "林远", "summary": "", "content": "", "card_type": "character"},
            {"name": "沈渡", "summary": "", "content": "", "card_type": "character"},
            {"name": "水培舱", "summary": "", "content": "", "card_type": "location"},
        ])
        anchor = cg._ghc_build_name_anchor({"main_character": "周恒"})
        assert "周恒" in anchor and "林远" in anchor and "沈渡" in anchor
        assert "水培舱" not in anchor
        assert "人名锚" in anchor

    def test_anchor_empty_without_any_names(self):
        cg = _cg()
        assert cg._ghc_build_name_anchor({}) == ""

    def test_constraint_prompt_contains_anchor(self):
        cg = _cg()
        blocks: list = []
        cg._ghc_append_core_constraints(blocks, {
            "core_details": ["【用户钦定】温暖结局是菜终于结果了"],
            "supporting_characters": ["林远", "沈渡"],
        })
        assert "人名锚" in blocks[0]
        assert "林远" in blocks[0] and "沈渡" in blocks[0]
