"""P321: stock-news cache names stay inside its cache directory and bad payloads do not crash."""

from __future__ import annotations

from core.stock_news_verification_mixin import StockNewsVerificationMixin


class _News(StockNewsVerificationMixin):
    def __init__(self, base_dir):
        self.base_dir = base_dir


def test_ticker_path_separators_cannot_escape_cache(tmp_path):
    news = _News(tmp_path)

    assert news._load_cached_stock_news("../../outside") == []
    news._save_cached_stock_news("../../outside", [{"title": "safe"}])

    cache_dir = tmp_path / "data" / "cache" / "stock_news"
    files = list(cache_dir.glob("*.json"))
    assert len(files) == 1
    assert files[0].parent == cache_dir.resolve()
    assert not (tmp_path / "data" / "cache" / "outside.json").exists()
    assert not (tmp_path / "outside.json").exists()


def test_empty_ticker_does_not_write_dot_json(tmp_path):
    news = _News(tmp_path)

    news._save_cached_stock_news("", [{"title": "safe"}])

    cache_dir = tmp_path / "data" / "cache" / "stock_news"
    assert list(cache_dir.glob("*.json")) == []


def test_non_serializable_rows_do_not_raise(tmp_path):
    news = _News(tmp_path)

    news._save_cached_stock_news("600519.SH", [{"title": object()}])

    cache = tmp_path / "data" / "cache" / "stock_news" / "600519_SH.json"
    assert not cache.exists()


def test_non_mapping_cached_payload_returns_empty(tmp_path):
    news = _News(tmp_path)
    cache_dir = tmp_path / "data" / "cache" / "stock_news"
    cache_dir.mkdir(parents=True)
    (cache_dir / "600519_SH.json").write_text("[]", encoding="utf-8")

    assert news._load_cached_stock_news("600519.SH") == []


def test_distinct_unsafe_tickers_do_not_share_cache_name(tmp_path):
    news = _News(tmp_path)

    first = news._stock_news_cache_file("中文/甲")
    second = news._stock_news_cache_file("中文\\乙")

    assert first != second
    assert first.parent == second.parent
