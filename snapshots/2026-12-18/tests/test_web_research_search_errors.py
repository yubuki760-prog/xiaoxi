"""搜索失败必须保留真实异常证据；全部使用假 Session，不访问网络。"""
from __future__ import annotations

from core.web_research_report import SearchProvider, WebResearchReportService


class TimeoutErrorLike(Exception):
    pass


def test_search_records_exception_type_url_and_message():
    provider = SearchProvider(timeout=3, max_results=1)
    attempted = []

    class Session:
        def get(self, url, **kwargs):
            attempted.append((url, kwargs["timeout"]))
            raise TimeoutErrorLike("timed out after 3s")

    provider._session = Session()

    assert provider.search("筱溪 资料") == []
    assert len(attempted) == 3
    assert provider.last_failures
    first = provider.last_failures[0]
    assert first["url"].startswith("https://duckduckgo.com/")
    assert first["error_type"] == "TimeoutErrorLike"
    assert "timed out after 3s" in first["error"]
    assert all(item["timeout"] == 3 for item in provider.last_failures)


def test_successful_search_clears_previous_failures():
    provider = SearchProvider()
    provider.last_failures = [{"url": "old", "error": "old"}]
    provider._search_urls = lambda query: ["https://example.com/search"]
    provider._search_one = lambda url: ["https://example.com/article"]

    assert provider.search("query") == ["https://example.com/article"]
    assert provider.last_failures == []


def test_report_carries_search_timeout_into_failures(tmp_path):
    class Provider:
        last_failures = [{
            "url": "https://duckduckgo.com/html/?q=test",
            "error_type": "ConnectTimeout",
            "error": "connect timed out",
            "timeout": 12,
        }]

        def search(self, query):
            return []

    service = WebResearchReportService(report_dir=tmp_path, search_provider=Provider())
    service._persist_search_knowledge = lambda request, synthesis: None

    result = service.generate_report("搜索并整理 测试资料")

    assert result.report_path
    assert any("ConnectTimeout" in item.error and "connect timed out" in item.error
               for item in result.failures)
    assert any("timeout=12s" in item.error for item in result.failures)
