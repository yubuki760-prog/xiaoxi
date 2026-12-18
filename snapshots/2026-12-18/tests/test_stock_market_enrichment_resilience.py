"""P371: 行情增强对坏快照、坏K线、坏补充数据与单源故障安全。"""
from __future__ import annotations

import math
from typing import Any, cast

from core.stock_market_enrichment_mixin import StockMarketEnrichmentMixin

ERR_SINA = "sina down"
ERR_NETEASE = "netease down"


class _Fetcher:
    def __init__(self) -> None:
        self.fetch_calls: list[list[str]] = []

    def fetch_recent_klines(self, tickers: list[str], days: int = 80) -> dict[str, Any]:
        self.fetch_calls.append(list(tickers))
        return {}


class _Enrichment(StockMarketEnrichmentMixin):
    def __init__(self) -> None:
        self.fetcher = _Fetcher()
        self.cached: list[str] = []
        self.snapshot_items: list[dict[str, Any]] = []
        self.sina_error = False
        self.netease_error = False

    def _safe_float(self, value: Any) -> float | None:
        if value in (None, "", "-", "N/D", "null", "NULL"):
            return None
        try:
            result = float(str(value).replace(",", "").replace("%", "").strip())
        except (TypeError, ValueError, OverflowError):
            return None
        return result if math.isfinite(result) else None

    def _attach_curve_slices(self, item: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        return None

    def _load_cached_real_klines(self, ticker: str) -> Any:
        self.cached.append(ticker)
        return None

    def _save_cached_real_klines(self, ticker: str, rows: Any) -> None:
        return None

    def _build_indicator_snapshot(self, points: Any) -> dict[str, Any]:
        return {"available": False, "indicator_count": 0}

    def _try_supplement_market_data(self, item: dict[str, Any]) -> None:
        return None

    def _apply_snapshot_indicator(self, item: dict[str, Any]) -> None:
        self.snapshot_items.append(item)

    def _fetch_sina_stock_detail(self, ticker: str) -> dict[str, Any]:
        if self.sina_error:
            raise RuntimeError(ERR_SINA)
        return {"latest_close": 10.0, "_source": "sina"}

    def _fetch_netease_stock_detail(self, ticker: str) -> dict[str, Any]:
        if self.netease_error:
            raise RuntimeError(ERR_NETEASE)
        return {"latest_close": 10.2, "pb": 1.5}


def test_snapshot_row_and_kline_rows_reject_bad_shapes() -> None:
    service = _Enrichment()
    assert service._is_real_a_share_snapshot_row(None) is False
    assert service._is_real_a_share_snapshot_row("bad") is False

    points, closes = service._ak_build_points([
        None,
        "bad-row",
        {"close": None},
        {"close": 0},
        {"close": "10.5", "open": "10"},
    ])
    assert closes == [10.5]
    assert len(points) == 1


def test_attach_trend_details_normalizes_limit_and_skips_bad_items() -> None:
    service = _Enrichment()
    ranking = [
        None,
        {"ticker": "000001.SZ"},
        {"ticker": "600000.SH"},
    ]
    service._attach_real_trend_details(ranking, max_kline_fetch=None)
    assert service.cached == ["000001.SZ", "600000.SH"]
    valid_ranking = cast(list[dict[str, Any]], ranking[1:])
    assert all("indicator_snapshot" in item for item in valid_ranking)

    service.cached.clear()
    service._attach_real_trend_details(None, max_kline_fetch=2)
    assert service.cached == []


def test_enhance_snapshot_drops_only_invalid_rows() -> None:
    service = _Enrichment()
    valid = {
        "ticker": "000001.SZ",
        "latest_close": 11.0,
        "previous_close": 10.0,
        "open": 10.5,
        "high": 11.2,
        "low": 10.4,
    }
    result = service._enhance_snapshot_data([None, "bad", valid])
    assert result == [valid]
    assert valid["pct_chg"] == 10.0
    assert valid["gap_pct"] == 5.0


def test_fusion_and_completeness_survive_non_mappings() -> None:
    service = _Enrichment()
    item = {"latest_close": 10.0}
    service._fuse_stock_data(item, None)
    service._fuse_stock_data(item, ["bad"])
    assert item["latest_close"] == 10.0
    assert service._assess_data_completeness(None)["completeness_ratio"] == 0.0

    completeness = service._assess_data_completeness(item)
    assert completeness["critical_missing"] is True
    assert "latest_close" in completeness["present_fields"]


def test_kline_application_and_consistency_survive_bad_rows_and_flags() -> None:
    service = _Enrichment()
    service._apply_kline_to_item(None, [{"close": 10}])
    item = {"ticker": "000001.SZ", "latest_close": 20.0, "data_consistency_flags": None}
    service._apply_kline_to_item(item, [None, {"close": 10.0}, {"close": 11.0}])
    assert item["data_consistency_flags"] == ["snapshot_kline_mismatch"]
    diff_pct = cast(float, item["snapshot_kline_diff_pct"])
    assert diff_pct > 0.5

    service._ak_check_consistency(None, [10.0], [{"close": 10.0}])
    service._backfill_kline_extra_fields(item, [None, "bad"])


def test_emergency_detail_isolates_each_source_failure() -> None:
    service = _Enrichment()
    service.sina_error = True
    merged = service._fetch_emergency_stock_detail("000001.SZ")
    assert merged["latest_close"] == 10.2
    assert merged["pb"] == 1.5
    assert merged["_source"] == "netease"

    service.netease_error = True
    assert service._fetch_emergency_stock_detail("000001.SZ") == {"_source": "emergency"}
