"""归档区间不可枚举时必须按待核处理，不能因倒置/巨大范围静默漏检或卡死。"""
from __future__ import annotations

import pytest

from core.projection_archive_status import (
    ArchiveRangeUnverifiableError,
    _archive_chapter_numbers,
    archived_range_has_stale_projection,
)


def test_reversed_range_is_unverifiable_but_non_numeric_has_no_range():
    with pytest.raises(ArchiveRangeUnverifiableError):
        _archive_chapter_numbers({"chapters": "10-2"})
    assert _archive_chapter_numbers({"chapters": "x-3"}) == []
    assert _archive_chapter_numbers({"formal_chapters": ["bad", None]}) == []


def test_huge_range_is_rejected_without_million_iteration():
    with pytest.raises(ArchiveRangeUnverifiableError):
        _archive_chapter_numbers({"chapters": "1-999999999"})


def test_unparseable_range_with_project_is_treated_as_stale(monkeypatch, tmp_path):
    class Store:
        def __init__(self, _root):
            raise AssertionError("无法枚举章节时不应打开全量区间检查")

    monkeypatch.setattr("core.chapter_state_store.ChapterStateStore", Store)
    assert archived_range_has_stale_projection(
        str(tmp_path), {"chapters": "10-2"},
    ) is True


def test_empty_range_without_project_remains_not_applicable():
    assert archived_range_has_stale_projection("", {"chapters": "10-2"}) is False
