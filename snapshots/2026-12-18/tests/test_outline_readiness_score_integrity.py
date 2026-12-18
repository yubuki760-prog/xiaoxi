from __future__ import annotations

import math

import pytest

from core.outline_readiness_gate import score_outline_structure


def _outline(**overrides):
    value = {
        "title": "书",
        "genre": "悬疑",
        "total_chapters": 1,
        "chapters": [{"title": "第一章", "summary": "开端"}],
    }
    value.update(overrides)
    return value


@pytest.mark.parametrize("declared", ["120", True, None, "bad", math.nan, 10**1000])
def test_malformed_declared_chapter_count_does_not_crash_score(declared):
    score = score_outline_structure(_outline(total_chapters=declared))

    assert isinstance(score, float)
    assert 0.0 <= score <= 100.0


def test_non_mapping_chapters_are_counted_as_incomplete():
    score = score_outline_structure(_outline(chapters=[None, "bad", {"title": "第一章"}]))

    assert 0.0 <= score < 100.0


@pytest.mark.parametrize("constraints", [None, [], "bad", {"forbidden_elements": "后宫"}, {"required_keywords": 123}])
def test_malformed_constraints_do_not_crash_score(constraints):
    score = score_outline_structure(_outline(constraints=constraints))

    assert isinstance(score, float)
    assert 0.0 <= score <= 100.0


def test_valid_constraints_still_affect_score():
    without = score_outline_structure(_outline())
    with_required = score_outline_structure(_outline(
        constraints={"required_keywords": ["开端"]},
    ))

    assert with_required > without
