"""异常修复统计与插值不得产生 >100% 成功率或伪造价格。"""
from __future__ import annotations

import json
import math

import pytest

from core.stock_anomaly_detector import (
    DataInterpolationRepair,
    StockAnomalyDetector,
    _calculate_zscore,
)


def _data_detector():
    return StockAnomalyDetector.__new__(StockAnomalyDetector)


@pytest.mark.parametrize("klines", [None, [None, "bad"]])
def test_data_anomalies_handle_none_and_non_mapping_rows(klines):
    reports = _data_detector().detect_data_anomalies({"symbol": "X", "klines": klines})
    assert reports
    assert all(math.isfinite(report.score) for report in reports)


def test_bad_and_non_finite_values_do_not_crash_or_pollute_reports():
    klines = [
        {"close": "bad", "volume": 1},
        {"close": math.inf, "volume": 2},
        {"close": 10.0, "volume": 3},
        {"close": 11.0, "volume": 4},
    ]
    reports = _data_detector().detect_data_anomalies({"symbol": "X", "klines": klines})
    payload = [report.to_dict() for report in reports]
    json.dumps(payload, allow_nan=False)
    assert any(report.anomaly_type.name == "DATA_MISSING" for report in reports)
    assert all(math.isfinite(report.score) for report in reports)


def test_extreme_finite_prices_do_not_overflow_ratio():
    klines = [{"close": 1e-300}, {"close": 1e308}]
    reports = _data_detector().detect_data_anomalies({"symbol": "X", "klines": klines})
    price_jumps = [r for r in reports if r.anomaly_type.name == "DATA_PRICE_JUMP"]
    assert price_jumps
    assert all(math.isfinite(r.context["change_ratio"]) for r in price_jumps)
    json.dumps([r.to_dict() for r in reports], allow_nan=False)


def test_strategy_success_ema_stays_bounded():
    detector = StockAnomalyDetector.__new__(StockAnomalyDetector)
    detector._strategy_success_rates = {"s": 0.5}

    for _ in range(50):
        detector._update_strategy_rate("s", True)

    assert 0.99 < detector._strategy_success_rates["s"] <= 1.0


def test_zscore_constant_history_uses_epsilon_without_explosion():
    score = _calculate_zscore(10.0, [10.0, 10.0, 10.0])

    assert score == 0.0
    assert math.isfinite(score)


def test_interpolate_multiple_gap_uses_linear_positions():
    result = DataInterpolationRepair._interpolate([10.0, None, None, 40.0])

    assert result == [10.0, 20.0, 30.0, 40.0]


def test_interpolate_rejects_non_finite_and_does_not_invent_zero():
    result = DataInterpolationRepair._interpolate(
        [10.0, math.inf, None, 40.0]
    )

    assert result[0] == 10.0
    assert result[-1] == 40.0
    assert all(math.isfinite(value) and value > 0 for value in result)


def test_interpolate_all_missing_raises_instead_of_fabricating_zero():
    with pytest.raises(ValueError, match="无有效"):
        DataInterpolationRepair._interpolate([None, None, math.nan])
