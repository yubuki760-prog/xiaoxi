"""P394: outline chapter lookup skips malformed rows without losing matches.

A machine_outline.json containing null/scalar entries or string chapter numbers
must not abort the real chapter lookup.  Exact numeric matching remains the
contract; zero/negative fallback outline sizes are clamped to one chapter.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.outline_manager import OutlineManager


@pytest.fixture
def manager() -> OutlineManager:
    obj = OutlineManager.__new__(OutlineManager)
    obj.log_callback = None
    return obj


def test_find_chapter_skips_bad_rows(manager: OutlineManager) -> None:
    target = {"chapter_num": 3, "title": "目标章"}
    chapters: list[Any] = [
        None,
        7,
        "bad",
        {},
        {"chapter_num": None},
        {"chapter_num": "3", "title": "字符串编号不精确匹配"},
        target,
    ]
    assert manager._find_chapter_in_list(chapters, 3) is target
    assert manager._find_chapter_in_list(chapters, 99) is None
    assert manager._find_chapter_in_list(cast(Any, None), 3) is None


def test_collect_machine_chapters_bad_volumes(manager: OutlineManager) -> None:
    data = {
        "volumes": [
            None,
            7,
            {"chapters": "bad"},
            {"chapters": [{"chapter_num": 1}]},
        ]
    }
    chapters, volume_only = manager._collect_machine_chapters(data)
    assert len(chapters) == 1
    assert volume_only is False
    assert manager._collect_machine_chapters(None) == ([], False)


def test_fallback_rule_based_clamps_bad_total(manager: OutlineManager) -> None:
    cast(Any, manager)._log = lambda *args, **kwargs: None
    result = manager._fallback_rule_based({"total_chapters": 0, "words_per_chapter": 0})
    outline = result["outline"]
    assert outline["total_chapters"] == 1
    assert outline["words_per_chapter"] == 2500
    assert len(outline["chapters"]) == 1

    defaulted = manager._fallback_rule_based({"total_chapters": None, "words_per_chapter": "bad"})
    assert defaulted["outline"]["total_chapters"] == 1
    assert defaulted["outline"]["words_per_chapter"] == 2500


def test_has_explicit_value_non_finite() -> None:
    assert OutlineManager._has_explicit_value("30") is True
    assert OutlineManager._has_explicit_value("bad") is False
    assert OutlineManager._has_explicit_value(float("nan")) is False
    assert OutlineManager._has_explicit_value(float("inf")) is False
    assert OutlineManager._has_explicit_value(True) is False
