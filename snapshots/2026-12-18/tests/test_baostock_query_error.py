"""BaoStock 查询失败仍按多源契约返回空，但必须记录原因并注销会话。"""
from __future__ import annotations

import logging
import sys

from core.stock_baostock_backend import BaoStockBackend


class _Result:
    def __init__(self, code="0", rows=None):
        self.error_code = code
        self.error_msg = "query rejected" if code != "0" else ""
        self.rows = list(rows or [])

    def next(self):
        return bool(self.rows)

    def get_row_data(self):
        return self.rows.pop(0)


class _BS:
    def __init__(self, result):
        self.result = result
        self.logout_calls = 0

    def login(self):
        return _Result()

    def query_history_k_data_plus(self, *_args, **_kwargs):
        return self.result

    def logout(self):
        self.logout_calls += 1


def test_query_error_is_logged_without_fake_rows(monkeypatch, caplog):
    fake = _BS(_Result(code="10001"))
    monkeypatch.setitem(sys.modules, "baostock", fake)
    backend = BaoStockBackend()

    with caplog.at_level(logging.WARNING):
        rows = backend.get_klines("600519.SH", days=5)

    assert rows == []
    assert fake.logout_calls == 1
    assert any("10001" in record.message and "query rejected" in record.message
               for record in caplog.records)
