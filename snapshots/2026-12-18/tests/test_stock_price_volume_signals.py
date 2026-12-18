"""量价信号必须使用真实开盘价、DMI/云图字段，并区分缺失量比与缩量。"""
from __future__ import annotations

import pytest

from core.stock_price_volume_signals_mixin import StockPriceVolumeSignalsMixin
from core.stock_technical_detail_mixin import StockTechnicalDetailMixin


class _Signals(StockPriceVolumeSignalsMixin, StockTechnicalDetailMixin):
    @staticmethod
    def _safe_float(value):
        if value in (None, "", "-"):
            return None
        return float(value)


def test_breakout_gap_uses_open_not_latest_price():
    signals = _Signals()
    technical = {}

    no_gap = signals._breakout_score(10.4, 10.5, 9.9, 10.0, technical, 10.0)
    high_open = signals._breakout_score(10.4, 10.5, 9.9, 10.0, technical, 10.5)

    assert high_open - no_gap == pytest.approx(2.0)


def test_dmi_reads_official_plus_di_and_minus_di():
    signals = _Signals()
    technical = {"available": True, "dmi": {"adx": 30, "plus_di": 20, "minus_di": 10}}

    assert signals._trend_strength_score(technical) == pytest.approx(5.0)


def test_ichimoku_computes_latest_position_against_real_cloud_span():
    signals = _Signals()
    technical = {"available": True, "ichimoku": {"senkou_a": 9.0, "senkou_b": 8.0}}

    assert signals._trend_strength_score(technical, latest=10.0) == pytest.approx(1.5)
    assert signals._trend_strength_score(technical, latest=7.0) == pytest.approx(-1.5)


@pytest.mark.parametrize("volume_ratio", [None, 0.0])
def test_missing_volume_ratio_does_not_trigger_shrink_penalty(volume_ratio):
    signals = _Signals()

    score = signals._volume_anomaly_score(volume_ratio, 2.0, 0.0, 1.0)

    assert score == pytest.approx(0.0)


def test_obv_handles_missing_technical_and_non_mapping_obv():
    signals = _Signals()

    assert signals._ftf1_obv(None, 1.0, 0.0, 0.0)[:4] == (0.0, 0.0, 0, 0)
    short, medium, _, _, trend, data, latest = signals._ftf1_obv(
        {"available": True, "obv": "bad"}, 1.0, 0.0, 0.0,
    )
    assert (short, medium, trend, data, latest) == (0.0, 0.0, None, {}, None)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), None, "-"])
def test_rsi_kdj_non_finite_values_do_not_pollute_scores(value):
    signals = _Signals()

    assert signals._ftf1_rsi_penalty(value) == (0.0, 0.0)
    assert signals._ftf1_kdj_penalty(value) == (0.0, 0.0)
