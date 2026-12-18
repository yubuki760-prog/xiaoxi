"""P374: 全A评分、排名、分批与新闻注入对坏行和坏因子安全。"""
from __future__ import annotations

import math
from typing import Any, cast

from core.stock_all_a_scan_mixin import StockAllAScanMixin


class _Scan(StockAllAScanMixin):
    def __init__(self) -> None:
        self._sector_analyzer = None

    def _safe_float_or_zero(self, value: Any) -> float:
        try:
            number = float(value or 0)
        except (TypeError, ValueError, OverflowError):
            return 0.0
        return number if math.isfinite(number) else 0.0

    def _extended_scoring_factors(self, raw: Any, sectors: Any, technical: Any) -> list[dict[str, Any]]:
        if raw.get("bad_factors"):
            return cast(list[dict[str, Any]], [None, "bad", {}, {"key": "momentum", "value": None}, {"key": "volatility", "value": "bad"}])
        return [
            {"key": "momentum", "value": 1.5},
            {"key": "volatility", "value": 0.2},
            {"key": "liquidity", "value": 0.3},
            {"key": "extreme_risk", "value": 0},
        ]

    def _future_prediction_profile(self, raw: Any, factors: Any, technical: Any) -> dict[str, Any]:
        return {"short_term_score_3d": 10, "prediction_confidence": 50}

    def _is_real_a_share_snapshot_row(self, row: Any) -> bool:
        return isinstance(row, dict) and bool(row.get("ticker"))

    def _raats_quality_filter(self, ranked: Any) -> list[dict[str, Any]]:
        return ranked

    def _raats_anomaly_mark(self, ranked: Any) -> None:
        return None

    def _raats_sector_weak_mark(self, ranked: Any, sector_scores: Any) -> None:
        return None


def test_score_one_bad_raw_technical_and_factor_rows() -> None:
    service = _Scan()
    assert service._raats_score_one(None, None, None)["ticker"] == ""
    raw = {
        "ticker": "000001.SZ", "pct_chg": None, "amplitude": "bad",
        "turnover": {}, "amount": "1e10000", "sector": None,
        "indicator_snapshot": None, "news_list": None,
        "bad_factors": True,
    }
    item = service._raats_score_one(raw, {"000001.SZ": None}, {"未分类": None})
    assert item["ticker"] == "000001.SZ"
    assert math.isfinite(item["reference_score"])
    assert item["data_freshness"]["news_count"] == 0
    assert item["technical_summary"]


def test_technical_and_consistency_bad_numbers_do_not_escape() -> None:
    service = _Scan()
    technical, score = service._raats_score_technical(
        {"indicator_snapshot": {"available": True, "technical_score": "bad"}},
        None,
        "000001.SZ",
    )
    assert isinstance(technical, dict)
    assert score == 0.0
    service._raats_score_reasons(None, "bad", {}, [], None, None, None)
    item = {"short_term_score_3d": "bad", "prediction_confidence": None}
    service._raats_score_consistency_check(item, None, "000001.SZ")


def test_rank_sort_normalizes_bad_scores_and_skips_non_mapping_rows() -> None:
    service = _Scan()
    ranked = [
        None,
        {"ticker": "A", "short_term_score_3d": None, "reference_score": "bad"},
        {"ticker": "B", "short_term_score_3d": 20},
    ]
    ranking, pool, limit = service._raats_apply_filters_and_rank(ranked, None, False, 1)
    assert [row["ticker"] for row in ranking] == ["B"]
    assert [row["ticker"] for row in pool] == ["A"]
    assert limit == 1


def test_prepare_batches_dedupes_bad_rows_and_normalizes_batch_size() -> None:
    service = _Scan()
    snapshot = [None, "bad", {}, {"ticker": "a"}, {"ticker": "A"}, {"ticker": "B"}]
    technicals, valid, batches, total = service._raats_prepare_valid_batches(snapshot, 1)
    assert [row["ticker"] for row in valid] == ["a", "B"]
    assert total == 2
    assert len(batches[0]) == 1
    assert "A" in technicals


def test_news_map_and_injection_skip_bad_rows() -> None:
    service = _Scan()
    news = [None, "bad", {"ticker": "A", "title": "x"}, {"ticker": None}]
    mapping = service._raats_build_stock_news_map(news)
    assert mapping == {"A": [{"ticker": "A", "title": "x"}]}
    batches: list[Any] = [[None, {"ticker": "A"}], "bad"]
    service._raats_inject_stock_news(batches, mapping)
    first_batch = cast(list[dict[str, Any]], batches[0])
    assert first_batch[1]["news_list"] == mapping["A"]
