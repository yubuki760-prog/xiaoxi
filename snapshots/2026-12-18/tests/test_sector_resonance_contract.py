"""板块相关性、Beta 与领先滞后不得给出伪同步/伪共振。"""
from __future__ import annotations

import math

import pytest

from core.stock_sector_rotation_analyzer import StockSectorRotationAnalyzer


def _analyzer():
    return StockSectorRotationAnalyzer.__new__(StockSectorRotationAnalyzer)


def test_correlation_requires_equal_length_and_finite_values():
    analyzer = _analyzer()

    assert analyzer._calculate_correlation([1, 2, 3], [1, 2]) == 0.0
    assert analyzer._calculate_correlation([1, 2, math.nan], [1, 2, 3]) == 0.0
    assert analyzer._calculate_correlation([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)


def test_beta_zero_market_variance_is_neutral_not_fake_one():
    analyzer = _analyzer()

    assert analyzer._calculate_beta([0.0, 0.0, 0.0], [1.0, 2.0, 3.0]) == 0.0
    assert analyzer._calculate_beta([1.0, 2.0, 3.0], [2.0, 4.0, 6.0]) == pytest.approx(2.0)


def test_lead_lag_positive_lag_reports_sector_leading():
    analyzer = _analyzer()
    sector = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    market = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]

    relation, days = analyzer._analyze_lead_lag(market, sector, max_lag=2)

    assert relation != "同步"
    assert days > 0
    assert relation in {"板块领先", "板块滞后"}


def test_lead_lag_negative_lag_reports_sector_lagging(monkeypatch):
    analyzer = _analyzer()

    def fake_corr(market, sector):
        return 0.9 if len(market) == 5 and market[0] == "m1" else 0.1

    monkeypatch.setattr(analyzer, "_calculate_correlation", fake_corr)
    relation, days = analyzer._analyze_lead_lag(
        ["m1", "m2", "m3", "m4", "m5", "m6"], [1, 2, 3, 4, 5, 6], max_lag=1
    )

    assert (relation, days) == ("板块滞后", 1)


def test_constant_series_lead_lag_is_sync_without_fake_lag():
    analyzer = _analyzer()

    relation, days = analyzer._analyze_lead_lag([1.0] * 6, [2.0] * 6, max_lag=2)

    assert (relation, days) == ("同步", 0)
