"""新浪行情截断行：核心价格有效时不得因缺失末尾涨跌字段整行丢弃。"""
from __future__ import annotations

from core.stock_sina_backend import SinaHTTPBackend


class _Response:
    def __init__(self, text: str):
        self.text = text
        self.status_code = 200


class _Session:
    def __init__(self, text: str):
        self.response = _Response(text)

    def get(self, *_args, **_kwargs):
        return self.response


def _backend(text: str) -> SinaHTTPBackend:
    backend = SinaHTTPBackend.__new__(SinaHTTPBackend)
    backend.timeout = 8
    backend.session = _Session(text)
    backend._available = None
    return backend


def _line(code: str, fields: list[object]) -> str:
    return f'var hq_str_{code}="' + ",".join(str(item) for item in fields) + '";'


def _core_fields() -> list[object]:
    # 0..9：名称、今开、昨收、最新、最高、最低、买一、卖一、成交量、成交额。
    return ["万科A", "10.40", "10.00", "10.80", "10.90", "10.30",
            "0", "0", "12345", "23000000"]


def test_32_field_row_keeps_quote_and_computes_missing_pct():
    # 总计32项：索引31涨跌额存在，索引32涨跌幅被截断。
    fields = _core_fields() + ["0"] * 21 + ["0.8"]
    result = _backend(_line("sz000002", fields)).get_snapshot(["000002.SZ"])

    snapshot = result["000002.SZ"]
    assert snapshot["latest_close"] == 10.8
    assert snapshot["previous_close"] == 10.0
    assert snapshot["pct_chg"] == 8.0
    assert snapshot["chg"] == 0.8
    assert snapshot["volume"] == 12345.0
    assert snapshot["amount"] == 23000000.0


def test_truncated_row_with_only_core_prices_is_usable():
    fields = _core_fields()[:6]
    result = _backend(_line("sz000002", fields)).get_snapshot(["000002.SZ"])

    snapshot = result["000002.SZ"]
    assert snapshot["latest_close"] == 10.8
    assert snapshot["pct_chg"] == 8.0
    assert snapshot["volume"] == 0.0
    assert snapshot["amount"] == 0.0


def test_zero_or_missing_latest_price_still_skips_row():
    zero = ["万科A", "0", "10", "0", "0", "0"] + ["0"] * 26
    missing = ["万科A", "10", "10", "", "10", "9"] + ["0"] * 26
    text = "\n".join([
        _line("sz000002", zero),
        _line("sz000003", missing),
    ])

    result = _backend(text).get_snapshot(["000002.SZ", "000003.SZ"])

    assert result == {}
