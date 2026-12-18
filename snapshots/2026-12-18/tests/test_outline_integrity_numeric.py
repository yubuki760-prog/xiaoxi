from __future__ import annotations

import math

import pytest

from core.outline_integrity_mixin import OutlineIntegrityMixin


class _Manager(OutlineIntegrityMixin):
    def _log(self, msg, level="INFO"):
        return None


def _outline(total_chapters, words_per_chapter=2500):
    return {
        "title": "书",
        "genre": "悬疑",
        "total_chapters": total_chapters,
        "words_per_chapter": words_per_chapter,
        "chapters": [],
    }


@pytest.mark.parametrize("value", [True, False, 1.9, math.nan, math.inf, 10**1000, {}, []])
def test_invalid_total_chapters_fail_required_fields(value):
    assert _Manager()._check_required_top_fields(_outline(value)) is False


def test_non_numeric_chapter_count_string_fails_required_fields():
    assert _Manager()._check_required_top_fields(_outline("300章")) is False


@pytest.mark.parametrize("value", [True, 0, -1, 1.5, math.nan, "bad"])
def test_invalid_words_per_chapter_fail_required_fields(value):
    assert _Manager()._check_required_top_fields(_outline(10, value)) is False


def test_valid_positive_integer_and_numeric_string_pass_top_fields():
    manager = _Manager()

    assert manager._check_required_top_fields(_outline(120, "3000")) is True
    assert manager._check_required_top_fields(_outline("120", 3000)) is True
