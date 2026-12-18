"""P299: corrupt splitter parameters and outline payloads must not break chapter planning."""

from __future__ import annotations

import pytest

from core.smart_chapter_splitter import SmartChapterSplitter


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), 10**30, "bad", [], {}])
def test_invalid_words_per_chapter_falls_back(bad: object) -> None:
    splitter = SmartChapterSplitter(words_per_chapter=bad)  # type: ignore[arg-type]

    assert splitter.words_per_chapter == 3000
    assert splitter.exaggeration_limit == 4000


def test_invalid_total_words_treated_as_zero() -> None:
    splitter = SmartChapterSplitter()

    assert splitter.calculate_optimal_chapter_count(float("nan")) == 1  # type: ignore[arg-type]
    assert splitter.calculate_optimal_chapter_count("bad") == 1  # type: ignore[arg-type]


def test_invalid_target_count_falls_back_to_auto() -> None:
    splitter = SmartChapterSplitter()
    content = "第一段。\n\n" * 20

    splits = splitter.split_into_chapters(content, target_count="bad")  # type: ignore[arg-type]

    assert sum(item.word_count for item in splits) == len(content)
    assert [item.start_pos for item in splits] == [0, *[item.end_pos for item in splits[:-1]]]


def test_non_mapping_outline_and_non_list_events_use_minimum() -> None:
    splitter = SmartChapterSplitter(words_per_chapter=2000)

    for outline in (None, "bad", [], {"key_events": None}, {"key_events": "not-a-list"}):
        guidance = splitter.get_word_count_guidance(outline)  # type: ignore[arg-type]
        assert guidance["target_ideal"] == 2000
        assert guidance["words_per_event"] == 2000 // 3
