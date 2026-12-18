"""个股新闻验证遇到坏行/空输入时只跳过坏数据，不中断整批评分。"""
from __future__ import annotations

from core.stock_news_verification_mixin import StockNewsVerificationMixin


class _News(StockNewsVerificationMixin):
    base_dir = None

    @staticmethod
    def _news_link_matches_content(_title, _text):
        return True

    @staticmethod
    def _sector_keyword_in_text(_sector, _text):
        return False


def _item(title="贵州茅台发布公告", url="https://example.com/a", **extra):
    row = {"title": title, "url": url, "article_text": title, "summary": ""}
    row.update(extra)
    return row


def test_score_skips_non_mapping_news_and_handles_none():
    news = _News()

    assert news._calculate_stock_news_score(None) == 0.0
    assert news._calculate_stock_news_score(["bad", None, _item()]) == 0.5


def test_verified_understanding_skips_bad_rows_and_none_news():
    news = _News()

    assert news._verified_news_understanding(None) == []
    rows = news._verified_news_understanding([
        "bad", None, 123, _item(),
        _item(title="无链接", url=""),
    ])
    assert len(rows) == 1
    assert rows[0]["title"] == "贵州茅台发布公告"


def test_verified_for_stock_accepts_bad_stock_and_skips_keyless_rows():
    news = _News()
    stock = {"company": "贵州茅台股份有限公司", "ticker": "600519.SH", "sector": "白酒"}
    rows = [
        "bad", None,
        _item(title="贵州茅台公告一", url="https://example.com/1"),
        _item(title="贵州茅台公告二", url="https://example.com/2"),
    ]

    assert news._verified_news_for_stock(rows, "bad-stock") == []
    verified = news._verified_news_for_stock(rows, stock)
    assert len(verified) == 2

    appended = []
    news._vns_append_row({}, "匹配", 1, set(), appended)
    assert appended == []
