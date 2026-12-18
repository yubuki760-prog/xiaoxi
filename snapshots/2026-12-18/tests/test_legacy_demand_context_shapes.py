"""Malformed ambient state must not abort demand parsing or corrupt list context."""

from __future__ import annotations

from core.user_demand_models import DemandContext


def test_invalid_numeric_state_falls_back_to_zero() -> None:
    context = DemandContext.from_state({
        "current_word_count": "很多",
        "chapter_count": object(),
        "conversation_turn": None,
    })

    assert context.current_word_count == 0
    assert context.chapter_count == 0
    assert context.conversation_turn == 0


def test_string_list_state_is_one_item_not_characters() -> None:
    context = DemandContext.from_state({
        "active_settings": "主角持有旧工牌",
        "recent_demands": "demand-1",
    })

    assert context.active_settings == ["主角持有旧工牌"]
    assert context.recent_demands == ["demand-1"]


def test_mapping_and_scalar_list_state_do_not_explode() -> None:
    context = DemandContext.from_state({
        "active_settings": {"name": "工牌"},
        "recent_demands": 7,
    })

    assert context.active_settings == []
    assert context.recent_demands == []


def test_valid_iterable_state_is_preserved() -> None:
    context = DemandContext.from_state({
        "active_settings": (item for item in ["旧工牌", "雨夜"]),
        "recent_demands": ["d1", "d2"],
    })

    assert context.active_settings == ["旧工牌", "雨夜"]
    assert context.recent_demands == ["d1", "d2"]
