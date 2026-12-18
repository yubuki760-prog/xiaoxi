"""P325: malformed stock detail rows degrade to neutral factors instead of crashing."""

from __future__ import annotations

import pytest

from core.safe_utils import safe_float, safe_int
from core.stock_technical_detail_mixin import StockTechnicalDetailMixin


class _Detail(StockTechnicalDetailMixin):
    def _safe_float(self, value):
        return safe_float(value, 0.0)

    def _safe_float_or_zero(self, value):
        return safe_float(value, 0.0)


def test_extract_metrics_rejects_non_mapping_raw():
    detail = _Detail()

    metrics = detail._esf_extract_metrics(None)

    assert len(metrics) == 16
    assert metrics[12] == "未分类"
    assert metrics[0] == 0.0


def test_price_context_bad_score_and_non_mapping_technical():
    detail = _Detail()

    score, position, gap = detail._esf_price_context(
        10, 9, 11, 8, 9, {"available": True, "technical_score": "bad"},
    )

    assert score == 0.0
    assert position == pytest.approx(200 / 3)
    assert gap == 0.0


def test_atr_and_dmi_accept_non_mapping_technical():
    detail = _Detail()

    atr = detail._esf_atr_volatility_factor(None, {"latest_close": 10})
    dmi_factors = []
    detail._esf_append_dmi_factor(None, dmi_factors)

    assert atr["value"] == 0.0
    assert [factor["key"] for factor in dmi_factors] == ["trend_strength_dmi"]


def test_consistency_skips_non_mapping_and_bad_values():
    detail = _Detail()
    factors = [
        None, "bad", 7,
        {"value": "positive"},
        {"value": 2},
        {"value": -1},
    ]

    detail._esf_append_consistency_factor(factors)

    assert factors[-1]["key"] == "factor_consistency"


def test_factor_handles_non_finite_and_bad_values():
    detail = _Detail()

    assert detail._factor("x", "X", float("nan"), "")["value"] == 0.0
    assert detail._factor("x", "X", object(), "")["value"] == 0.0
    assert safe_int("bad", 3) == 3
