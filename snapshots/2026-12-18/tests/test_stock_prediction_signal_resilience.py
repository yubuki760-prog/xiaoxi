"""P381: 预测信号 Mixin 对坏技术指标、因子和评分安全。"""
from __future__ import annotations

import math
from typing import Any

from core.stock_prediction_signal_mixin import StockPredictionSignalMixin


class _Signal(StockPredictionSignalMixin):
    def _safe_float(self, value: Any) -> float | None:
        if value in (None, "", "null", "None"):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    def _mean_reversion_penalty(self, score: Any) -> float:
        return 0.0


def test_extract_indicators_and_limit_up_shrink_bad_inputs() -> None:
    signal = _Signal()
    values = signal._fpp_extract_technical_indicators(None, None)
    assert values == (None, None, None, False, 0.0, 0.0)
    assert signal._fppe_rsi(None) is None
    assert signal._fppe_kdj(None) is None
    assert signal._fppe_macd(None) is None
    assert signal._fppe_rsi({"rsi14": {"value": "bad"}}) is None
    assert signal._fppe_kdj({"kdj": {"j": None}}) is None

    limit, pct, ratio = signal._fppe_limit_up_shrink({"pct_chg": "9.8", "volume_ratio": "0.5"})
    assert limit is True
    assert pct == 9.8
    assert ratio == 0.5


def test_momentum_completeness_and_atr_bad_values() -> None:
    signal = _Signal()
    compressed, amplifier, momentum = signal._fpp_compute_momentum_amp(None, None)
    assert (compressed, amplifier, momentum) == (0, 1.0, 0)
    assert signal._fpp_compute_momentum_amp({"momentum": "bad"}, None)[0] == 0

    penalty, details = signal._fpp_data_completeness_penalty(None)
    assert details["missing_ratio"] == 1.0
    assert math.isfinite(penalty)
    assert signal._fpp_atr_adjustment(None, None) == (0, 0, 0)
    assert signal._fpp_atr_adjustment({"latest_close": 100}, {"available": True, "atr": 1}) == (0, 0, 0)


def test_consistency_and_reversion_helpers_normalize_scores() -> None:
    signal = _Signal()
    penalty, reasons = signal._fpp_consistency_penalty(None, "bad", 10, 1, -1, 1)
    assert penalty > 0
    assert reasons
    assert signal._fpp_sign(None) == 0
    assert signal._fpp_apply_consistency_damping(None, 1, 2, 3) == (1, 2, 3)
    values = signal._fpp_apply_mean_reversion(None, "bad", 3)
    assert len(values) == 6
    assert all(math.isfinite(value) for value in values[:3])


def test_backfill_consistency_skips_bad_factor_rows() -> None:
    signal = _Signal()
    factors = [None, "bad", {"key": "prediction_consistency", "value": 1}]
    signal._fpp_backfill_consistency(factors, None, None)
    updated = factors[-1]
    assert isinstance(updated, dict)
    assert updated["value"] == 0.0


def test_csi_basic_calculations_do_not_crash() -> None:
    assert _Signal._csi_day_range(None, None, None) == 0
    assert _Signal._csi_rsi(None, None, None) == 50
    assert _Signal._csi_kdj(None, None, None, 0, None) == (50, 50, 50)
    assert _Signal._csi_macd(None, None, None) == (0, 0, 0)
    boll = _Signal._csi_boll(None, None, None)
    assert isinstance(boll, tuple)
    assert len(boll) == 5
    assert _Signal._csi_obv(None, None) == "neutral"
    assert _Signal._csi_atr(None, None, None) == 0
