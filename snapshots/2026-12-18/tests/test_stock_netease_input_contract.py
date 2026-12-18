"""网易 K 线与共享数字解析必须拒绝非法代码、非正价和非有限数。"""
from __future__ import annotations

import pytest

from core.stock_source_helpers import _to_float
from core.stock_netease_backend import NetEaseHTTPBackend


@pytest.mark.parametrize("value", [
    float("nan"), float("inf"), float("-inf"), "NaN", "Infinity", "-Infinity",
])
def test_to_float_rejects_non_finite_values(value):
    assert _to_float(value) is None


def test_to_float_keeps_finite_number():
    assert _to_float("12.50") == 12.5


class _Response:
    encoding = "utf-8"

    def __init__(self, text: str):
        self.text = text


class _Session:
    def __init__(self, text: str):
        self.text = text
        self.urls: list[str] = []

    def get(self, url, timeout=None):
        self.urls.append(url)
        return _Response(self.text)


def _csv(close: str, date: str = "2026-12-15") -> str:
    values = [date, "1", "示例", close, "11", "9", "10", "10", "1", "1",
              "0.1", "1000", "10000", "100000"]
    return ",".join(values)


def _backend(text: str) -> tuple[NetEaseHTTPBackend, _Session]:
    session = _Session(text)
    backend = NetEaseHTTPBackend.__new__(NetEaseHTTPBackend)
    backend.timeout = 5
    backend.session = session
    return backend, session


@pytest.mark.parametrize("ticker", ["abc.SH", "60000.SH", "6000000.SH", "600519"])
def test_netease_rejects_malformed_ticker_before_http(ticker):
    backend, session = _backend(_csv("10"))
    assert backend.get_klines(ticker) == []
    assert session.urls == []


@pytest.mark.parametrize("close", ["", "0", "-1", "NaN", "Infinity"])
def test_netease_skips_invalid_close(close):
    header = "日期,代码,名称,TCLOSE,HIGH,LOW,TOPEN,LCLOSE,CHG,PCHG,TURNOVER,VOTURNOVER,VATURNOVER,TCAP"
    backend, _ = _backend("\n".join([header, _csv("10"), _csv(close, "2026-12-16")]))
    rows = backend.get_klines("600519.SH", days=5)
    assert [row["close"] for row in rows] == [10.0]
