"""全A快照 fltt=2 已是浮点元/元单位，不得再次除以100或乘10000。"""
from __future__ import annotations

from core.stock_multi_source import MultiSourceAggregator


def test_fltt2_prices_amounts_and_previous_close_contract():
    row = MultiSourceAggregator._parse_snapshot_row({
        "f12": "600519", "f13": 1, "f14": "贵州茅台",
        "f2": 1800.5, "f3": 1.23, "f6": 230000000.0,
        "f15": 1810.0, "f16": 1780.0, "f17": 1790.0, "f18": 1778.0,
        "f20": 2260000000000.0,
    })

    assert row["latest_close"] == 1800.5
    assert row["pct_chg"] == 1.23
    assert row["amount"] == 230000000.0
    assert row["market_cap"] == 2260000000000.0
    assert row["previous_close"] == 1778.0
    assert row["prev_close"] == 1778.0


def test_dash_and_bad_numeric_fields_do_not_raise():
    row = MultiSourceAggregator._parse_snapshot_row({
        "f12": "600519", "f13": 1, "f2": "-", "f3": "bad", "f6": None,
        "f15": "-", "f18": "1778.0",
    })

    assert row["latest_close"] == 0.0
    assert row["pct_chg"] == 0.0
    assert row["amount"] == 0.0
    assert row["high"] == 0.0
    assert row["previous_close"] == 1778.0
