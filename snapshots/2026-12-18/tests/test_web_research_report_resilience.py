"""P324: malformed LLM/report payloads must fall back and render safely."""

from __future__ import annotations

from core.web_research_report import (
    HtmlReportWriter,
    ReportSynthesizer,
    SourceResult,
    WebResearchRequest,
)


def _request():
    return WebResearchRequest(mode="keyword", query="测试主题")


def test_non_mapping_llm_response_falls_back():
    synthesizer = ReportSynthesizer(llm_call=lambda *_args, **_kwargs: None)

    report = synthesizer.synthesize(_request(), [SourceResult(url="https://example.com", text="来源正文" * 20)])

    assert report["summary"]
    assert report["findings"]


def test_non_string_llm_content_falls_back():
    synthesizer = ReportSynthesizer(
        llm_call=lambda *_args, **_kwargs: {"success": True, "content": {"text": "bad"}},
    )

    report = synthesizer.synthesize(_request(), [SourceResult(url="https://example.com", text="来源正文" * 20)])

    assert report["details"]
    assert "bad" not in str(report["summary"])


def test_html_render_normalizes_string_and_bad_list_fields(tmp_path):
    writer = HtmlReportWriter(tmp_path)
    synthesis = {
        "summary": "摘要",
        "findings": "这是一整段发现",
        "details": "详细",
        "risks": None,
        "suggestions": 7,
    }

    html = writer._render(
        "标题", "查询", "keyword", synthesis,
        [SourceResult(url="https://example.com")], [],
    )

    assert "这是一整段发现" in html
    assert "<li>这是一整段发现</li>" in html
    assert "无" in html


def test_html_render_skips_non_mapping_sources(tmp_path):
    writer = HtmlReportWriter(tmp_path)

    html = writer._render(
        "标题", "查询", "keyword", {},
        ["bad", None], [7, None],
    )

    assert "无可用来源" in html
