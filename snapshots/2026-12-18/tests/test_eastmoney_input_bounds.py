"""东方财富 K线/新闻参数边界：坏 days 不应静默空结果，负 limit 不应无限收集。"""
from __future__ import annotations

from core.stock_eastmoney_backend import EastmoneyHTTPBackend


class _Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"data": {"klines": []}, "news": []}


class _Session:
    def __init__(self):
        self.urls = []

    def get(self, url, **_kwargs):
        self.urls.append(url)
        return _Response()


def _backend():
    backend = EastmoneyHTTPBackend.__new__(EastmoneyHTTPBackend)
    backend.__dict__.update(timeout=5, session=_Session(), name="eastmoney_http")
    return backend


def test_bad_or_negative_days_uses_safe_request_limit():
    backend = _backend()
    assert backend.get_klines("600519.SH", days="bad") == []
    assert "lmt=60" in backend.session.urls[-1]
    assert backend.get_klines("600519.SH", days=-5) == []
    assert "lmt=30" in backend.session.urls[-1]


def test_zero_news_limit_skips_request_and_negative_defaults():
    backend = _backend()
    assert backend.get_news("600519.SH", limit=0) == []
    assert backend.session.urls == []
    assert backend.get_news("600519.SH", limit=-1) == []
    assert len(backend.session.urls) == 1
    assert backend.get_news("600519.SH", limit="bad") == []
    assert len(backend.session.urls) == 2
