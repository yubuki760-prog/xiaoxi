"""P372: 数据质量评分、风险因子与多源补全对坏输入安全。"""
from __future__ import annotations

import math
from typing import Any, cast

import pytest

from core.stock_data_quality_mixin import StockDataQualityMixin
from core.stock_technical_factors_mixin import StockTechnicalFactorsMixin

ERR_SINA = "sina"
ERR_NETEASE = "netease"


class _Response:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self.payload


class _Session:
    def __init__(self) -> None:
        self.payload: Any = {"data": {}}

    def get(self, *args: Any, **kwargs: Any) -> Any:
        return _Response(self.payload)


class _Quality(StockDataQualityMixin):
    def __init__(self) -> None:
        self.fetcher = type("Fetcher", (), {"session": _Session()})()
        self.sina_error = False
        self.netease_error = False
        self.needs_fuse = False

    def _safe_float(self, value: Any) -> float | None:
        if value in (None, "", "-", "N/D", "null", "NULL"):
            return None
        try:
            result = float(str(value).replace(",", "").replace("%", "").strip())
        except (TypeError, ValueError, OverflowError):
            return None
        return result if math.isfinite(result) else None

    def _assess_data_completeness(self, item: Any) -> dict[str, Any]:
        return {
            "critical_missing": self.needs_fuse,
            "completeness_ratio": 0.0 if self.needs_fuse else 1.0,
        }

    def _fuse_stock_data(self, item: Any, data: Any) -> None:
        if isinstance(item, dict) and isinstance(data, dict):
            item.update(data)

    def _fetch_sina_stock_detail(self, ticker: str) -> dict[str, Any]:
        if self.sina_error:
            raise RuntimeError(ERR_SINA)
        return {"latest_close": 10.0}

    def _fetch_netease_stock_detail(self, ticker: str) -> dict[str, Any]:
        if self.netease_error:
            raise RuntimeError(ERR_NETEASE)
        return {"pb": 1.2}


def _safe_float(value: Any) -> float | None:
    if value in (None, "", "-", "N/D", "null", "NULL"):
        return None
    try:
        result = float(str(value).replace(",", "").replace("%", "").strip())
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


class _Factors(StockTechnicalFactorsMixin, StockDataQualityMixin):
    _safe_float = staticmethod(_safe_float)

    def _safe_float_or_zero(self, value: Any) -> float:
        return _safe_float(value) or 0.0


@pytest.mark.parametrize("method", [
    "_dq_core_price_score",
    "_dq_liquidity_score",
    "_dq_fundamental_score",
    "_dq_time_score",
    "_dq_latest_range_score",
    "_dq_open_range_score",
    "_dq_prev_range_score",
    "_dq_pct_consistency_score",
    "_dq_turnover_amount_score",
    "_dic_range_consistency",
    "_dic_pct_consistency",
    "_dic_amplitude_consistency",
    "_dic_amount_turnover_consistency",
    "_dic_price_positive",
])
def test_quality_scores_accept_non_mapping_and_bad_numeric_fields(method: str) -> None:
    service = _Quality()
    missing_result = service.__getattribute__(method)(None, 10.0)
    assert math.isfinite(missing_result)
    assert service.__getattribute__(method)({}, 10.0) == pytest.approx(missing_result)
    raw = {
        "latest_close": None,
        "previous_close": "bad",
        "open": object(),
        "high": [],
        "low": "9,5",
        "pct_chg": {},
        "amplitude": "inf",
        "turnover": "NaN",
        "amount": "1e10000",
        "market_cap": -1,
        "sector": ["科技"],
        "time": object(),
    }
    result = service.__getattribute__(method)(raw, 10.0)
    assert isinstance(result, float)
    assert math.isfinite(result)


def test_fis_helpers_normalize_factor_map_technical_and_numbers() -> None:
    assert StockDataQualityMixin._fis_dynamic_base(None, "bad", float("inf")) >= 2.0
    reasons: list[str] = []
    score = _Quality()._fis_check_base(1.0, reasons, [], None, "bad", -1, None, None)
    assert isinstance(score, (int, float))
    for method in ("_fis_check_extremes", "_fis_check_conflicts", "_fis_check_sector_data"):
        reasons = []
        score = getattr(StockDataQualityMixin, method)(1.0, reasons, None)
        assert score == 1.0


def test_real_score_and_fis_entries_survive_bad_factor_rows() -> None:
    class _Scoring(_Quality):
        _data_quality_score = __import__(
            "core.stock_news_learning", fromlist=["StockNewsLearningSession"],
        ).StockNewsLearningSession._data_quality_score

    assert math.isfinite(_Scoring()._data_quality_score(None))

    factors = _Factors()
    raw = {"stock_specific_news": None, "amplitude": "bad", "volume_ratio": None, "turnover": {}}
    bad_factors = cast(list[dict[str, Any]], [None, "bad", {}, {"key": "data_quality", "value": None}])
    value, reasons = factors._future_instability_score(raw, bad_factors, cast(Any, None))
    assert math.isfinite(value)
    assert reasons


def test_tmm_bad_item_data_and_network_failures_do_not_escape() -> None:
    service = _Quality()
    assert service._tmm_needs_supplement(None) is True
    service._tmm_fill_cap(None, {"f116": 1})
    service._tmm_fill_cap({}, None)
    service._tmm_fill_ratio_pb({}, ["bad"])
    service._tmm_fill_sector_turnover({}, None)
    service._tmm_fill_pe_amplitude({}, "bad")

    assert service._tmm_apply_eastmoney(None, "000001.SZ") is False
    assert service._tmm_apply_eastmoney({}, None) is False
    service.fetcher.session.payload = []
    assert service._tmm_apply_eastmoney({}, "000001.SZ") is False

    service._tmm_multisource_fuse(None, "000001.SZ")
    service._tmm_multisource_fuse({}, None)
    service.needs_fuse = True
    service.sina_error = True
    service.netease_error = True
    item: dict[str, Any] = {}
    service._tmm_multisource_fuse(item, "000001.SZ")
    assert item["_data_completeness"]["critical_missing"] is True
