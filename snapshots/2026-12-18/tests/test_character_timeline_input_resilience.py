"""P383: 人物时间线对 targets/names/entries 容器和非法章号安全。"""
from __future__ import annotations

from typing import Any, cast

from core.character_timeline_entries import (
    build_snapshot,
    normalize_entries,
    normalize_entry,
    retrieve_related,
    verify_entries,
)


def test_normalize_entry_bad_targets_and_numbers() -> None:
    assert cast(Any, normalize_entry({"content": "经历", "targets": 7}))["targets"] == ["7"]
    assert cast(Any, normalize_entry({"content": "经历", "targets": [None, "甲", 3]}))["targets"] == ["甲", "3"]
    assert cast(Any, normalize_entry({"content": "经历", "chapter_start": "bad"}))["chapter_start"] == 0
    assert cast(Any, normalize_entry({"content": "经历", "chapter_start": 8, "chapter_end": 2}))["chapter_end"] == 8


def test_normalize_entries_bad_container() -> None:
    assert normalize_entries(None) == []
    assert normalize_entries(7) == []
    assert normalize_entries({"entries": None}) == []
    assert normalize_entries({"entries": [None, "bad", {"content": "有效"}]}) != []
    assert normalize_entries([None, {"content": "有效"}])


def test_snapshot_names_and_recent_limit_bad_values() -> None:
    entries = [{"content": "成长", "type": "成长", "chapter_start": 1, "character": "甲"}]
    assert build_snapshot(entries, 1, names="甲")["growth"] is not None
    assert build_snapshot(entries, 1, names=7)["growth"] is None
    assert build_snapshot(entries, 1, max_recent=None)["recent"]
    assert build_snapshot(entries, 1, max_recent=-2)["recent"] == []


def test_retrieve_related_bad_text_chapter_limit() -> None:
    entries = [{"content": "甲发现秘密", "character": "甲", "chapter_start": 1}]
    assert retrieve_related(entries, None, None) == []
    assert retrieve_related(entries, "秘密", 1, limit=None) != []
    assert retrieve_related(entries, "秘密", 1, limit=-1) == []


def test_verify_entries_bad_root_and_window() -> None:
    assert verify_entries(None, "正文")["kept"] == []
    assert verify_entries({}, "正文")["kept"] == []
    assert verify_entries([None, {"content": "x"}], "正文")["kept"] == [0]
    assert verify_entries([{"content": "x", "evidence": "不存在"}], "正文", window=None)["mode"] == "skip"
