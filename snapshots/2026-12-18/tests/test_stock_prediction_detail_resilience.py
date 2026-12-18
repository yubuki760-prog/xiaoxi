"""股票提示词与置信度对缺失/非有限历史数据必须可降级，不得中断整批分析。"""
from __future__ import annotations

import math

from core.stock_prediction_detail_mixin import StockPredictionDetailMixin as Mixin


def test_volume_detail_accepts_missing_values():
    text = Mixin._lpos_volume_detail(None, "?", None)
    assert "量比: 0.00" in text
    assert "换手率: 0.00%" in text
    assert "成交额: 0万" in text


def test_volume_detail_rejects_nan_and_negative_values():
    text = Mixin._lpos_volume_detail(float("nan"), float("inf"), -100)
    assert "量比: 0.00" in text
    assert "换手率: 0.00%" in text
    assert "成交额: 0万" in text


def test_sector_detail_without_rank_accepts_bad_emotion():
    text = Mixin._lpos_sector_detail("银行", "?", "?", "?", None)
    assert "情绪评分+0.0" in text


def test_risk_checklist_accepts_missing_values():
    text = Mixin._lpos_risk_checklist(None, None, None, None, None, None)
    assert isinstance(text, str)


def _engine():
    return Mixin()


def test_confidence_bad_numeric_inputs_do_not_crash_or_produce_nan():
    engine = _engine()
    confidence = engine._calculate_prediction_confidence(
        {}, {"data_quality": None, "data_freshness": "bad"},
        {"available": True, "kline_count": None},
        float("nan"), float("inf"),
    )
    assert math.isfinite(confidence)
    assert confidence >= 0


def test_negative_instability_never_adds_confidence():
    engine = _engine()
    baseline = engine._cpc_instability_bonus(0)
    assert engine._cpc_instability_bonus(-100) == baseline
