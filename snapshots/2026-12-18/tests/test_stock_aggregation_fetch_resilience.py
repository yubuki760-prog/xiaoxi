"""P373: 多源行情聚合对坏 ticker、坏响应、非法 limit 与脏行安全。"""
from __future__ import annotations

import math
from typing import Any

from core.stock_aggregation_fetch_mixin import StockAggregationFetchMixin

ERR_SOURCE = "source down"


class _Aggregation(StockAggregationFetchMixin):
    def __init__(self) -> None:
        self._backends: dict[str, Any] = {}
        self.snapshots: list[Any] = []
        self.news: list[Any] = []
        self.klines: dict[str, Any] = {}

    def available_sources(self) -> list[str]:
        return ["bad", "good"]

    def _try_snapshot(self, source: str, tickers: Any) -> Any:
        if source == "bad":
            raise RuntimeError(ERR_SOURCE)
        return self.snapshots.pop(0) if self.snapshots else {}

    def _try_klines(self, source: str, ticker: str, days: int) -> Any:
        return self.klines.get(ticker)

    def _validate_klines(self, rows: Any, ticker: str) -> list[dict[str, Any]]:
        return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []

    def _is_better_field_value(self, old: Any, new: Any) -> bool:
        return old in (None, "", 0, 0.0) and new not in (None, "")

    def _try_news(self, source: str, ticker: str, limit: int) -> Any:
        return self.news.pop(0) if self.news else []

    def _parse_snapshot_row(self, item: Any) -> dict[str, Any] | None:
        return item if isinstance(item, dict) and item.get("ticker") else None


def test_snapshot_merge_isolates_bad_sources_and_rows() -> None:
    service = _Aggregation()
    service.snapshots = [{"000001.SZ": None, "600000.SH": {"latest_close": 10}}]
    merged = service.get_snapshot([None, 7, "000001.SZ"], source_priority="auto")
    assert merged == {"600000.SH": {"latest_close": 10}}

    service.snapshots = [{"000001.SZ": {"latest_close": 11}}]
    assert service.get_snapshot("000001.SZ", source_priority="all") == {"000001.SZ": {"latest_close": 11}}
    assert service.get_snapshot([], source_priority="all") == {}


def test_klines_days_and_batch_tickers_are_normalized() -> None:
    service = _Aggregation()
    service.klines["000001.SZ"] = [{"close": 10}, None]
    rows = service.get_klines("000001.SZ", days=None, source_priority="good")
    assert rows == [{"close": 10}]
    assert service.get_klines(None, days="bad") == []
    assert service._best_validated_klines(None, "000001.SZ", 10) == ([], "")

    batch = service.fetch_recent_klines([None, 7, "000001.SZ"], days=10)
    assert batch["000001.SZ"] == [{"close": 10}]
    assert None not in batch


def test_news_merge_and_feed_normalize_bad_articles_and_limits() -> None:
    service = _Aggregation()
    service.news = [[None, "bad", {"title": "A"}], {"data": None}]
    items = service.get_news("000001.SZ", limit=None, source_priority="all")
    assert items == [{"title": "A"}]
    assert service.get_news(None, limit="bad") == []

    assert service._normalize_news_article(None, "x") is None
    article = {"title": " 标题 ", "source": None, "digest": "x" * 500}
    normalized = service._normalize_news_article(article, "kind")
    assert normalized is not None
    assert normalized["title"] == "标题"
    assert len(normalized["summary"]) == 200


def test_all_a_pages_accept_mapping_and_list_diff() -> None:
    service = _Aggregation()
    rows: list[dict[str, Any]] = []
    service._append_snapshot_rows([None, "bad", {"ticker": "000001.SZ"}], rows, 10)
    assert len(rows) == 1
    service._append_snapshot_rows({"diff": [{"ticker": "600000.SH"}]}, rows, 10)
    assert len(rows) == 2
    assert service.fetch_all_a_share_snapshot(limit=None) == []


def test_prices_and_week_trends_survive_bad_numeric_values() -> None:
    service = _Aggregation()
    prices = service._price_fields({"latest_close": None, "pct_chg": "bad", "volume": "1e10000"})
    assert prices["price"] == 0.0
    assert all(math.isfinite(value) for value in prices.values())
    assert service._price_fields(None)["price"] == 0.0

    service.klines["000001.SZ"] = [None, {"close": 10}, {"close": 11}]
    trends = service.fetch_week_trends([None, "000001.SZ", 7])
    assert trends["000001.SZ"]["week_pct_chg"] == 10.0

    assert service.fetch_stock_specific_news(None) == []
    assert service.fetch_stock_specific_news({"ticker": "000001.SZ"}, limit=None) == []
