"""Malformed narrative state must not corrupt or abort chapter prompt assembly."""

from __future__ import annotations

from typing import Any, cast

import pytest

from core.narrative_contract import (
    build_arc_contract,
    build_foreshadow_contract,
    build_memory_contract,
    build_outline_contract,
    build_setting_contract,
)


def test_arc_string_thread_is_not_split_into_characters() -> None:
    text = build_arc_contract({"suspense": "旧工牌来自何处"})

    assert "悬念维护：旧工牌来自何处" in text
    assert "旧；工；牌" not in text


@pytest.mark.parametrize("arc_state", [
    {"suspense": 7},
    {"theme": {"question": "身份"}},
    {"warnings": 3},
])
def test_arc_malformed_collections_do_not_abort_prompt_building(arc_state) -> None:
    text = build_arc_contract(arc_state)

    assert "叙事契约" in text


def test_malformed_seed_and_fact_collections_are_ignored_safely() -> None:
    foreshadow = build_foreshadow_contract(cast(Any, 7), 3)
    outline = build_outline_contract(cast(Any, 9))
    valid = build_foreshadow_contract([{"description": "旧工牌来源"}], 7)
    valid_outline = build_outline_contract(["主角持有旧工牌"])

    assert foreshadow == ""
    assert "已立设定" not in outline
    assert "旧工牌来源" in valid
    assert "主角持有旧工牌" in valid_outline


def test_malformed_existing_cards_do_not_abort_setting_contract() -> None:
    text = build_setting_contract(cast(Any, 7), ["既有事实"])

    assert "既有事实" in text
    assert "与下列既有设定保持一致" not in text


def test_one_shot_iterables_remain_supported() -> None:
    arc = build_arc_contract({"suspense": (item for item in ["旧工牌来源"])})
    memory = build_memory_contract({"facts": (item for item in ["仍持有工牌"])})
    seeds = build_foreshadow_contract(({"description": "旧工牌来源"} for _ in range(1)), 3)
    cards = build_setting_contract({"name": "工牌"} for _ in range(1))

    assert "旧工牌来源" in arc
    assert "仍持有工牌" in memory
    assert "旧工牌来源" in seeds
    assert "工牌" in cards
