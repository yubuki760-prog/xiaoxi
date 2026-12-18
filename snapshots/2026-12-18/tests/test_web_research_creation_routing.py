"""明确的长篇小说创作需求不得因“研究/分析/整理”等题材词进入网页研究。"""

from pathlib import Path

from core.web_research_report import is_web_research_report_prompt


def test_full_creation_brief_is_not_web_research():
    root = Path(__file__).resolve().parents[1]
    document = (
        root / "test_output/novel_generation_tests/筱溪聊天输入母版_公开功法卡组v1.md"
    ).read_text(encoding="utf-8")
    start = document.index("```text") + len("```text")
    prompt = document[start:document.index("```", start)].strip()

    assert len(prompt) > 1000
    assert is_web_research_report_prompt(prompt) is False


def test_real_research_requests_still_route_to_web_research():
    assert is_web_research_report_prompt("搜索并整理2026年新能源汽车市场分析报告") is True
    assert is_web_research_report_prompt("根据 https://example.com 写一份研究报告") is True


def test_explicit_research_request_inside_creation_discussion_can_still_route():
    prompt = "我想写小说，但先搜索并整理一份真实的城市马拉松赛事研究报告作为资料"
    assert is_web_research_report_prompt(prompt) is True
