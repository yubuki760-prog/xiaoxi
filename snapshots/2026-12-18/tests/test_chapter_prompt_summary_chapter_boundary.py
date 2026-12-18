"""前情摘要格式化章号边界：非法/缺失章号不得崩溃或注入，字符串章号须显式待核（GI-20261216-173132-ed5f1b）。"""
import pytest

from core.chapter_prompt_summary import format_context_summary


def test_invalid_previous_and_card_chapter_rows_do_not_crash_or_inject():
    context = {
        "previous_summaries": [
            {"chapter": None, "summary": "空章号摘要"},
            {"chapter": True, "summary": "布尔章号摘要"},
            {"chapter": "bad", "summary": "非数字章号摘要"},
            {"chapter": 0, "summary": "零章号摘要"},
            {"chapter": -1, "summary": "负章号摘要"},
            {"chapter": 2, "summary": "正常第二章摘要"},
        ],
        "card_summaries": [
            {"chapter": None, "summary": "空章号卡片"},
            {"chapter": True, "summary": "布尔章号卡片"},
            {"chapter": 4, "summary": "正常第四章卡片"},
        ],
    }
    out = format_context_summary(context, chapter_num=5)
    assert "正常第二章摘要" in out
    assert "正常第四章卡片" in out
    for dropped in (
        "空章号摘要", "布尔章号摘要", "非数字章号摘要", "零章号摘要", "负章号摘要",
        "空章号卡片", "布尔章号卡片",
    ):
        assert dropped not in out
    assert "invalid" in out


def test_numeric_string_chapter_orders_and_marks_unverified_without_crash():
    context = {
        "previous_summaries": [
            {"chapter": "3", "summary": "字符串第三章摘要"},
            {"chapter": "99", "summary": "字符串未来章摘要"},
        ],
        "card_summaries": [
            {"chapter": "4", "summary": "字符串第四章卡片"},
        ],
    }
    out = format_context_summary(context, chapter_num=5)
    assert "字符串第三章摘要" in out
    assert "字符串第四章卡片" in out
    assert "字符串未来章摘要" not in out
    assert out.count("章号待核") >= 2
    assert "第3章" in out and "第4章" in out


def test_bool_chapter_num_rejected_and_int_semantics_unchanged():
    context = {"previous_summaries": [{"chapter": 2, "summary": "第二章摘要"}]}
    with pytest.raises(ValueError):
        format_context_summary(context, chapter_num=True)
    with pytest.raises(ValueError):
        format_context_summary(context, chapter_num="5")
    assert "第一章" in format_context_summary(context, chapter_num=1)
    out = format_context_summary(context, chapter_num=5)
    assert "第二章摘要" in out
    assert format_context_summary({"previous_summaries": []}, chapter_num=5) == "无前情提要"
