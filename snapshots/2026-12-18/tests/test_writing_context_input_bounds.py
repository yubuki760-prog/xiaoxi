"""写作上下文摘要/反馈遇到坏章号、未来章和零预算时不得污染提示词。"""
from __future__ import annotations

from core.writing_context_contract import (
    ContextBudget,
    normalize_feedback,
    select_recent_summaries,
)


def _summary(chapter, text="旧摘要"):
    return {"chapter": chapter, "summary": text}


def test_bad_chapter_values_are_skipped_without_crashing():
    rows = [_summary("bad"), _summary(None), _summary(2), _summary(1)]
    selected = select_recent_summaries(rows, 3, ContextBudget(recent_chapters=3))
    assert [row["chapter"] for row in selected] == [1, 2]


def test_invalid_current_chapter_fails_closed_for_future_rows():
    rows = [_summary(1), _summary(99)]
    selected = select_recent_summaries(rows, "bad", ContextBudget(recent_chapters=3))
    assert selected == []


def test_zero_feedback_limit_returns_empty():
    assert normalize_feedback(["建议"], max_items=0) == []


def test_negative_feedback_limit_returns_empty():
    assert normalize_feedback(["建议"], max_items=-1) == []
