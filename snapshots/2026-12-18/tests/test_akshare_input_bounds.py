"""Akshare K线/新闻参数必须有确定边界，不能让负数或坏类型产生意外切片。"""
from __future__ import annotations

from tests.test_r4_char_stock_multi_source import _ak_backend, _FakeAk, _FakeDF


def _hist():
    return _FakeDF(
        [{"日期": f"2026-01-{day:02d}", "收盘": str(10 + day)} for day in range(1, 5)],
        ["日期", "收盘"],
    )


def _news():
    return _FakeDF(
        [{"发布时间": "2026-01-01", "新闻标题": f"新闻{index}"} for index in range(4)],
        ["发布时间", "新闻标题"],
    )


def test_negative_or_invalid_days_uses_lower_bound_and_default():
    backend = _ak_backend(_FakeAk(hist=_hist()))

    assert len(backend.get_klines("600519.SH", days=-5)) == 4
    assert len(backend.get_klines("600519.SH", days="bad")) == 4


def test_news_limit_negative_does_not_drop_last_row_and_bad_limit_defaults():
    backend = _ak_backend(_FakeAk(news=_news()))

    negative = backend.get_news("600519.SH", limit=-1)
    assert [item["title"] for item in negative] == [f"新闻{i}" for i in range(4)]

    invalid = backend.get_news("600519.SH", limit="bad")
    assert len(invalid) == 4

    zero = backend.get_news("600519.SH", limit=0)
    assert zero == []
