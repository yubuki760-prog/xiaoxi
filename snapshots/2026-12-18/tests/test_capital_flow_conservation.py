"""资金流估算必须守恒，订单中性方向也不能凭空漏掉成交额。"""
from __future__ import annotations

import threading

import pytest

from core.stock_capital_flow_analyzer import (
    CapitalFlowDirection,
    CapitalFlowSnapshot,
    StockCapitalFlowAnalyzer,
    _calculate_weighted_flow,
)


def _analyzer():
    analyzer = StockCapitalFlowAnalyzer.__new__(StockCapitalFlowAnalyzer)
    analyzer._history_lock = threading.RLock()
    analyzer._stock_flow_history = {}
    analyzer._cache_lock = threading.RLock()
    analyzer._concentration_cache = {}
    analyzer._sustainability_cache = {}
    analyzer._auto_save = lambda: None
    analyzer._publish_to_bus = lambda snapshot: None
    analyzer._detect_anomaly = lambda snapshot: None
    return analyzer


@pytest.mark.parametrize(
    ("open_price", "close", "high", "low"),
    [(10, 11, 11, 9), (10, 9, 11, 9), (10, 12, 12, 8), (10, 8, 12, 8), (1, 100, 100, 1)],
)
def test_price_volume_inflow_outflow_are_nonnegative_and_conserve_total(
    open_price, close, high, low
):
    analyzer = _analyzer()
    snapshot = CapitalFlowSnapshot(stock_code="600000", volume=1000)

    result = analyzer._calculate_from_price_volume(
        snapshot, open_price, close, high, low, 1000
    )

    expected_total = 1000 * (high + low) / 2
    assert result.total_inflow >= 0
    assert result.total_outflow >= 0
    assert result.total_inflow + result.total_outflow == pytest.approx(expected_total)
    assert result.net_inflow == pytest.approx(
        result.total_inflow - result.total_outflow
    )
    for name in (
        "super_large_inflow", "super_large_outflow", "large_inflow",
        "large_outflow", "medium_inflow", "medium_outflow",
        "small_inflow", "small_outflow",
    ):
        assert getattr(result, name) >= 0


def test_weighted_flow_never_exceeds_total_turnover():
    for open_price, close, high, low in ((10, 12, 12, 8), (1, 100, 100, 1)):
        net = _calculate_weighted_flow(open_price, close, high, low, 1000)
        total = 1000 * (high + low) / 2
        assert -total <= net <= total


def test_neutral_orders_are_counted_as_neutral_without_fake_direction(monkeypatch):
    analyzer = _analyzer()
    monkeypatch.setattr(
        "core.stock_capital_flow_analyzer._calculate_flow_direction",
        lambda *args: CapitalFlowDirection.NEUTRAL,
    )
    snapshot = CapitalFlowSnapshot(stock_code="600000")
    orders = [{"price": 10.0, "volume": 100, "amount": 1000.0}]

    result = analyzer._calculate_from_orders(snapshot, orders, 10, 10, 10, 10)

    # 中性单不伪装成流入/流出，但也不能从总成交统计中消失。
    assert result.total_inflow + result.total_outflow == 0
    assert result.neutral_amount == 1000.0
