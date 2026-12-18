"""非逐字引文只允许在高相似同源正文窗口内做语义复核。"""
from __future__ import annotations

from core.quality_quote_context import corresponding_quote_context


def test_inserted_words_still_find_same_source_context():
    quote = "另一名调查员戴上手套，从沈砚秋手中取走金属盒。他的动作专业高效"
    chapter = "另一名调查员迅速戴上手套，从沈砚秋手中取走了黑色金属盒。他的动作专业且高效。"

    context = corresponding_quote_context(quote, chapter)

    assert "另一名调查员" in context
    assert "他的动作" in context


def test_unrelated_quote_has_no_context_and_cannot_be_semantically_refuted():
    quote = "沈砚秋举起刀指向他，随后他转身离开房间"
    chapter = "今天天气很好，沈砚秋在档案室整理旧报纸，直到傍晚才离开。"

    assert corresponding_quote_context(quote, chapter) == ""
