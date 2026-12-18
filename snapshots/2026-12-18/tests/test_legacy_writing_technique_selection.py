"""P35：写作技巧选择的数量、位置、题材与标签契约。"""
from __future__ import annotations

import pytest

from core.writing_technique_injector import WritingTechniqueLibrary


@pytest.fixture
def library():
    return WritingTechniqueLibrary()


def test_negative_and_non_integer_limits_fail_explicitly(library):
    for limit in (-1, None, "3", 1.5, True):
        with pytest.raises(ValueError, match="max_techniques"):
            library.select_techniques("middle", max_techniques=limit)


def test_zero_limit_is_explicit_empty_selection(library):
    assert library.select_techniques("middle", max_techniques=0) == []
    assert library.generate_injection_prompt("middle", max_techniques=0) == ""


def test_invalid_chapter_position_fails_instead_of_empty_prompt(library):
    with pytest.raises(ValueError, match="章节位置"):
        library.select_techniques("climx")
    with pytest.raises(ValueError, match="章节位置"):
        library.generate_injection_prompt("")


def test_position_and_genre_are_normalized(library):
    assert library.select_techniques(" MIDDLE ", genre=" 悬疑 ") == library.select_techniques(
        "middle", genre="悬疑"
    )


def test_required_tags_mean_all_tags(library):
    selected = library.select_techniques(
        "middle",
        required_tags=["描写", "情感"],
    )

    assert selected
    assert all({"描写", "情感"} <= set(item.tags) for item in selected)


def test_genre_filter_keeps_general_and_matching_specific_techniques(library):
    suspense = library.select_techniques("beginning", genre="悬疑", max_techniques=10)
    romance = library.select_techniques("beginning", genre="言情", max_techniques=10)

    assert any(item.id == "macguffin" for item in suspense)
    assert all(not item.applicable_genres or "言情" in item.applicable_genres for item in romance)


def test_prompt_contains_only_selected_count_and_instructions(library):
    prompt = library.generate_injection_prompt("beginning", max_techniques=2)

    assert "专业写作技巧指令" in prompt
    assert prompt.count("【技巧") <= 2
    assert "必须遵守" in prompt
