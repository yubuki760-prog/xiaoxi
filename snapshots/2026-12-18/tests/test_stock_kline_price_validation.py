"""测试：股票 K 线/快照解析与共享校验拒绝零价与负收盘价（GI-20261217-014145-d3ec48）。

覆盖 EM/AK/TS 三源 K 线行、AK/TS 快照行、EM 原始快照解析与共享 _validate_klines：
零价与负收盘价不得进入下游；缺失语义（缺值回退/缺 f2 置空）保持不变。
"""
from __future__ import annotations

from core.stock_aggregation_validation_mixin import StockAggregationValidationMixin
from core.stock_source_parsers import (
    _ak_kline_row,
    _ak_snapshot_row,
    _em_kline_row,
    _ts_kline_row,
    _ts_snapshot_row,
)


class _Harness(StockAggregationValidationMixin):
    pass


def _em_kline(close: str) -> str:
    return f"2026-12-15,10.00,{close},10.50,9.50,12345"


def _row(date: str, close: float, open_: float | None = None) -> dict:
    o = close if open_ is None else open_
    return {
        "date": date, "open": o, "high": max(o, close) + 1, "low": min(o, close) - 1,
        "close": close, "volume": 100.0,
    }


def test_em_kline_rejects_zero_close():
    assert _em_kline_row(_em_kline("0"), "em") is None


def test_em_kline_rejects_negative_close():
    assert _em_kline_row(_em_kline("-1.50"), "em") is None


def test_em_kline_keeps_valid_close():
    row = _em_kline_row(_em_kline("10.00"), "em")
    assert row is not None and row["close"] == 10.0


def test_ak_kline_rejects_zero_and_negative_close():
    base = {"日期": "2026-12-15", "开盘": 10.0, "最高": 10.5, "最低": 9.5, "成交量": 100.0}
    assert _ak_kline_row({**base, "收盘": 0.0}, "日期", "ak") is None
    assert _ak_kline_row({**base, "收盘": -1.0}, "日期", "ak") is None
    assert _ak_kline_row({**base, "收盘": 10.0}, "日期", "ak") is not None


def test_ts_kline_rejects_zero_and_negative_close():
    base = {"date": "20261215", "open": 10.0, "high": 10.5, "low": 9.5, "vol": 100.0}
    assert _ts_kline_row({**base, "close": 0.0}, "ts") is None
    assert _ts_kline_row({**base, "close": -2.0}, "ts") is None
    assert _ts_kline_row({**base, "close": 10.0}, "ts") is not None


def test_shared_validation_skips_non_positive_ohlc():
    h = _Harness()
    rows = [
        _row("bad-close", 0.0),
        _row("bad-neg-close", -5.0),
        {**_row("bad-low", 10.0), "low": -1.0},
        _row("ok-1", 10.0),
        _row("ok-2", 11.0),
    ]
    out = h._validate_klines(rows, "TEST")
    assert [r["date"] for r in out] == ["ok-1", "ok-2"], out


def test_shared_validation_checks_single_row_list():
    h = _Harness()
    assert h._validate_klines([_row("bad", 0.0)], "TEST") == []
    out = h._validate_klines([_row("ok", 10.0)], "TEST")
    assert len(out) == 1 and out[0]["close"] == 10.0


def test_ak_snapshot_rejects_zero_and_negative_latest():
    base = {"name": "X", "涨跌幅": 1.2}
    assert _ak_snapshot_row({**base, "最新价": 0.0}, "name", "name", "000001.SZ", "ak") is None
    assert _ak_snapshot_row({**base, "最新价": -3.0}, "name", "name", "000001.SZ", "ak") is None
    assert _ak_snapshot_row({**base, "最新价": 10.0}, "name", "name", "000001.SZ", "ak") is not None


def test_ts_snapshot_rejects_zero_and_negative_close():
    base = {"pct_chg": 1.2}
    assert _ts_snapshot_row({**base, "close": 0.0}, "000001.SZ", {}, "ts") is None
    assert _ts_snapshot_row({**base, "close": -1.85}, "000001.SZ", {}, "ts") is None
    assert _ts_snapshot_row({**base, "close": 10.0}, "000001.SZ", {}, "ts") is not None


def test_em_raw_snapshot_rejects_non_positive_f2():
    item_neg = {"f12": "000001", "f13": 0, "f14": "X", "f2": -1.85, "f3": 1.2}
    assert StockAggregationValidationMixin._parse_snapshot_row(item_neg) == {}
    item_zero = {"f12": "000001", "f13": 0, "f14": "X", "f2": 0, "f3": 1.2}
    assert StockAggregationValidationMixin._parse_snapshot_row(item_zero) == {}


def test_em_raw_snapshot_missing_f2_keeps_empty_semantics():
    item = {"f12": "000001", "f13": 0, "f14": "X", "f3": 1.2}
    row = StockAggregationValidationMixin._parse_snapshot_row(item)
    assert row and row["latest_close"] == 0.0, row
