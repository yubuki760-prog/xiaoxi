"""P311: the last-resort story generator must not fail on malformed inputs."""

from __future__ import annotations

from typing import Any

import pytest

from core.story_aware_fallback_generator import StoryAwareFallbackGenerator


@pytest.fixture
def generator() -> StoryAwareFallbackGenerator:
    return StoryAwareFallbackGenerator(log_callback=lambda *_a, **_k: None)


def test_analyze_profile_coerces_non_text_inputs(generator: StoryAwareFallbackGenerator) -> None:
    profile = generator.analyze_story_profile(
        genre={"bad": "dict"},  # type: ignore[arg-type]
        main_character=None,
        synopsis=["nested"],  # type: ignore[arg-type]
        chapter_outline=None,
        world_setting=123,  # type: ignore[arg-type]
    )

    assert profile.genre == "{'bad': 'dict'}"
    assert profile.story_type in {"通用剧情", "成长冒险", "都市生活", "悬疑解谜", "科幻未来", "甜宠言情"}


@pytest.mark.parametrize("count", [0, -1, float("nan"), "bad"])
def test_selectors_normalize_count(
    generator: StoryAwareFallbackGenerator, count: Any
) -> None:
    profile = generator.analyze_story_profile("都市", "甲")

    assert generator.select_scene_elements(["房间"], profile, count) == []
    assert generator.select_opening_hooks(["开始"], profile, count) == []
    assert generator.select_transition_phrases(["然而"], profile, count) == []


def test_generate_content_with_non_string_character_does_not_crash(
    generator: StoryAwareFallbackGenerator,
) -> None:
    content = generator.generate_chapter_content(
        genre="都市",
        main_character={"name": "甲"},  # type: ignore[arg-type]
        synopsis=None,
    )

    assert "走进" in content
    assert "{'name': '甲'}" in content
