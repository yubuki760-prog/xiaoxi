"""全 A 排名遇到坏因子/技术指标/排序值时不得整批中断或传播 NaN。"""
from __future__ import annotations

from core.stock_all_a_rank_detail_mixin import StockAllARankDetailMixin


class _Ranker(StockAllARankDetailMixin):
    def _safe_float_or_zero(self, value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return 0.0
        return number if number == number and abs(number) != float("inf") else 0.0

    def _extended_scoring_factors(self, *_args):
        return [
            {"key": "momentum", "value": "bad"},
            {"key": "volatility", "value": float("nan")},
            {"key": "liquidity", "value": 1.5},
            {"key": "extreme_risk", "value": -2},
        ]

    def _future_prediction_profile(self, *_args):
        return {}


def test_row_metrics_sanitizes_bad_factor_and_technical_values():
    ranker = _Ranker()
    technicals = {"600519.SH": {"available": True, "technical_score": "bad"}}
    raw = {"pct_chg": "1.2", "sector": "白酒"}

    metrics = ranker._raac_row_metrics("600519.SH", raw, {"白酒": "bad"}, technicals)

    assert metrics[6] == 0.0
    assert metrics[9:12] == (0.0, 0.0, 1.5)
    assert metrics[12] == 0.0
    assert metrics[13] == 2.0
    assert metrics[14] == -0.5


def test_process_one_row_skips_non_mapping_factor_row():
    ranker = _Ranker()
    ranker.__dict__["_extended_scoring_factors"] = lambda *_args: ["bad"]
    ranker.__dict__["_is_real_a_share_snapshot_row"] = lambda _raw: True
    raw = {"ticker": "600519.SH", "pct_chg": 1}

    result = ranker._raac_process_one_row({}, raw, set(), {})
    assert result is not None
    assert result["extended_factor_count"] == 1
    assert result["reference_score"] == 0.0


def test_sort_key_normalizes_non_finite_scores():
    ranker = _Ranker()
    ranker.__dict__["_raacpf_quality_mark"] = lambda rows: rows
    ranker.__dict__["_raacpf_anomaly_mark"] = lambda _rows: None
    ranker.__dict__["_raacpf_sector_mark"] = lambda _rows, _scores: None
    rows = [
        {"reference_score": 2, "short_term_score_3d": float("nan")},
        {"reference_score": 1, "short_term_score_3d": 4},
    ]

    result = ranker._raac_apply_post_filters(rows, {})

    assert [row["reference_score"] for row in result] == [1, 2]
    assert [row["rank"] for row in result] == [1, 2]
