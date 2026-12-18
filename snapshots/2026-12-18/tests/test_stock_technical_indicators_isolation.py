"""TechnicalIndicatorEngine 坏行情隔离与量价对齐契约（自量价信号测试按职责拆分）。"""
from __future__ import annotations

import math

import pytest


def _make_klines(count=32):
    return [
        {
            "date": f"D{i:02d}",
            "close": 10.0 + i * 0.1,
            "high": 10.2 + i * 0.1,
            "low": 9.8 + i * 0.1,
            "volume": 1000.0 + i * 10,
        }
        for i in range(count)
    ]


def _nonfinite_paths(value, prefix="$"):
    paths = []
    if isinstance(value, float) and not math.isfinite(value):
        paths.append(prefix)
    elif isinstance(value, dict):
        for key, item in value.items():
            paths.extend(_nonfinite_paths(item, f"{prefix}.{key}"))
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            paths.extend(_nonfinite_paths(item, f"{prefix}[{index}]"))
    return paths


def test_analyze_volume_stays_aligned_after_filtered_bad_row():
    from core.stock_technical_indicators import TechnicalIndicatorEngine

    klines = _make_klines()
    klines[10]["close"] = None
    engine = TechnicalIndicatorEngine()

    valid_rows = [row for row in klines if row.get("close") is not None]
    expected_obv = engine.obv(
        [row["close"] for row in valid_rows],
        [float(row.get("volume", 0)) for row in valid_rows],
    )[-1]

    analysis = engine.analyze(klines)

    assert analysis["obv"]["latest"] == pytest.approx(expected_obv)


def test_analyze_missing_first_volume_keeps_rest_of_series():
    from core.stock_technical_indicators import TechnicalIndicatorEngine

    klines = _make_klines()
    klines[0].pop("volume")
    engine = TechnicalIndicatorEngine()

    expected_obv = engine.obv(
        [row["close"] for row in klines],
        [float(row.get("volume", 0)) for row in klines],
    )[-1]

    analysis = engine.analyze(klines)

    assert analysis["obv"]["latest"] == pytest.approx(expected_obv)


def test_analyze_enhanced_survives_bad_rows_and_keeps_alignment():
    from core.stock_technical_indicators import TechnicalIndicatorEngine

    klines = _make_klines()
    klines[10]["close"] = None
    klines[2].pop("high")
    klines[0].pop("volume")
    engine = TechnicalIndicatorEngine()

    analysis = engine.analyze_enhanced(klines)

    # 与 analyze() 同口径：坏行过滤后按有效行计算，量价对齐
    expected_obv = engine.analyze(klines)["obv"]["latest"]
    assert analysis["enhanced"]["obv"] == pytest.approx(expected_obv)


@pytest.mark.parametrize("bad_close", [float("nan"), float("inf"), float("-inf"), 1e200, 1e308])
def test_analyze_isolates_nonfinite_and_extreme_close(bad_close):
    from core.stock_technical_indicators import TechnicalIndicatorEngine

    klines = _make_klines()
    klines[15]["close"] = bad_close
    engine = TechnicalIndicatorEngine()

    analysis = engine.analyze(klines)
    enhanced = engine.analyze_enhanced(klines)

    # NaN/Inf/极端价格行被隔离：不抛异常、输出全有限、恰好剔除 1 行
    assert analysis["available"] is True
    assert analysis["kline_count"] == 31
    assert _nonfinite_paths(analysis) == []
    assert _nonfinite_paths(enhanced) == []


def test_analyze_nonfinite_volume_treated_as_missing_not_overflow():
    from core.stock_technical_indicators import TechnicalIndicatorEngine

    klines = _make_klines()
    klines[5]["volume"] = float("nan")
    klines[6]["volume"] = float("inf")
    klines[7]["volume"] = 1e308
    engine = TechnicalIndicatorEngine()

    analysis = engine.analyze(klines)

    assert _nonfinite_paths(analysis) == []
    expected_obv = engine.obv(
        [row["close"] for row in klines],
        [0.0 if index in (5, 6, 7) else float(row["volume"]) for index, row in enumerate(klines)],
    )[-1]
    assert analysis["obv"]["latest"] == pytest.approx(expected_obv)
