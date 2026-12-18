"""Malformed feedback fields must skip one record, not abort trend aggregation."""

from __future__ import annotations

import pytest

from core.reader_feedback_loop import parse_feedback_record, summarize_feedback_trends

BASE = {"content": "人物动机需要更连贯", "chapter_no": 3, "tags": ["指错"]}


@pytest.mark.parametrize("tags", [None, "指错", 123, {"tag": "指错"}, [None, "指错"]])
def test_invalid_or_mixed_tags_are_handled(tags):
    record = parse_feedback_record({**BASE, "tags": tags})

    if tags == [None, "指错"]:
        assert record is None
    elif isinstance(tags, str):
        assert record is not None
        assert record.tags == ["指错"]
    elif tags is None:
        assert record is not None
        assert record.tags == []
    else:
        assert record is None


@pytest.mark.parametrize("chapter", [float("inf"), "bad", -2])
def test_invalid_chapter_is_rejected(chapter):
    assert parse_feedback_record({**BASE, "chapter_no": chapter}) is None


@pytest.mark.parametrize("content", [None, {"text": "坏内容"}, ["坏内容"]])
def test_non_text_content_is_not_stringified(content):
    assert parse_feedback_record({**BASE, "content": content}) is None


def test_trend_summary_skips_bad_dict_and_keeps_valid_records():
    summary = summarize_feedback_trends([
        {**BASE, "chapter_no": 1},
        {**BASE, "chapter_no": 2},
        {"content": "bad tags", "tags": 123},
    ])

    assert summary["error_fix_items"]
    assert len(summary["error_fix_items"]) == 2
