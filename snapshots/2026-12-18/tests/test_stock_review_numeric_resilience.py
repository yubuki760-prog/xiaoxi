"""复盘报表的板块统计、百分比与风险等级不得被脏数值打断或误判。"""
from __future__ import annotations

import math

from core.stock_review_operations_mixin import StockReviewOperationsMixin as Mixin


class _Review(Mixin):
    def _sector_peers_for_item(self, item, ranked):
        return ranked


def test_sector_precompute_skips_bad_scores_in_average():
    review = _Review()
    ranking = [
        {"ticker": "a", "sector": "银行", "short_term_score_3d": 20, "long_term_score_15d": 40},
        {"ticker": "b", "sector": "银行", "short_term_score_3d": None, "long_term_score_15d": "?"},
        {"ticker": "c", "sector": "银行", "short_term_score_3d": float("nan"), "long_term_score_15d": 60},
    ]
    review._precompute_sector_rank_stats(ranking)
    by_ticker = {row["ticker"]: row for row in ranking}
    assert by_ticker["a"]["_precomputed_sector_avg_short"] == 6.67
    assert by_ticker["a"]["_precomputed_sector_avg_long"] == 33.33
    assert math.isfinite(by_ticker["b"]["_precomputed_sector_pct_vs_avg"])


def test_fallback_sector_stats_bad_values_do_not_crash():
    review = _Review()
    item = {"ticker": "a", "sector": "银行", "short_term_score_3d": None}
    ranked = [item, {"ticker": "b", "short_term_score_3d": "bad", "long_term_score_15d": float("inf")}]
    result = review._fallback_sector_rank_stats(item, ranked)
    assert result[1] == 2
    assert all(math.isfinite(value) for value in result[2:])


def test_format_pct_cell_bad_or_non_finite_is_missing():
    review = _Review()
    for value in (None, "", "?", float("nan"), float("inf")):
        assert review._format_pct_cell(value) == "数据缺失"
    assert review._format_pct_cell("1.25") == "1.25%"


def test_rank_risk_bad_values_are_unavailable_not_low_risk():
    review = _Review()
    assert review._rank_risk_level(None, 50, 50)[0] == "数据缺失"
    assert review._rank_risk_level(30, "?", 50)[0] == "数据缺失"
    assert review._rank_risk_level(30, 50, float("nan"))[0] == "数据缺失"
    assert review._rank_risk_level(10, 80, 80)[0] == "低风险"
