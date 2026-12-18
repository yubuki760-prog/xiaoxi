"""Tushare 查询窗口与新闻条数不得被负数/坏类型反向计算。"""
from __future__ import annotations

from tests.test_r4_char_stock_multi_source import _FakeDF, _FakePro, _ts_backend


def _klines():
    return _FakeDF(
        [{"trade_date": f"202601{day:02d}", "close": str(10 + day)} for day in range(1, 5)],
        ["trade_date", "close"],
    )


def test_negative_days_does_not_query_future_start_and_bad_days_defaults():
    pro = _FakePro(daily_klines=_klines())
    backend = _ts_backend(pro)

    assert len(backend.get_klines("600519.SH", days=-100)) == 4
    assert len(backend.get_klines("600519.SH", days="bad")) == 4


def test_news_bad_limit_defaults_and_zero_stops_before_scan():
    news = _FakeDF(
        [{"title": f"600519新闻{index}", "content": "600519"} for index in range(4)],
        ["title", "content"],
    )
    pro = _FakePro(news=news)
    backend = _ts_backend(pro)

    assert len(backend.get_news("600519.SH", limit="bad")) == 4
    assert backend.get_news("600519.SH", limit=0) == []
    assert backend.get_news("600519.SH", limit=-1) != []
