"""静态类型报告中可复现的运行期边界缺陷回归。"""

from __future__ import annotations

from core.cross_module_coordinator import AggregatedEvent, CrossModuleCoordinator
from core.dialog_analyzer import DialogAnalyzer
from core.lore_retriever import LoreRetriever


def test_current_load_counts_aggregated_events_not_container_length():
    coordinator = object.__new__(CrossModuleCoordinator)
    coordinator._last_load_check = 0.0
    coordinator._load_check_interval = 1.0
    coordinator._aggregated_events = {
        "a": AggregatedEvent(event_name="a", events=[("m", {}), ("m", {})]),
        "b": AggregatedEvent(event_name="b", events=[("m", {})]),
    }

    assert coordinator._get_current_load() == 0.03


def test_dialog_extract_accepts_none_conversation_with_prompt(monkeypatch):
    analyzer = object.__new__(DialogAnalyzer)
    analyzer.REQUIRED_FIELDS = {"title": "", "genre": ""}
    analyzer._log = lambda *args, **kwargs: None
    monkeypatch.setattr(analyzer, "_extract_with_llm", lambda text: None)
    monkeypatch.setattr(
        analyzer,
        "_extract_with_rules",
        lambda text: {"title": "测试", "core_details": ""},
    )

    result = analyzer.extract_spec(None, user_prompt="写一个都市故事")

    assert result["title"] == "测试"


def test_lore_retriever_normalizes_structured_outline_before_search(monkeypatch):
    retriever = object.__new__(LoreRetriever)
    retriever.vector_memory = None
    retriever._log = lambda *args, **kwargs: None
    seen = []
    monkeypatch.setattr(
        retriever,
        "_retrieve_structured_lore",
        lambda outline, top_n=5: seen.append(outline) or [],
    )
    monkeypatch.setattr(retriever, "_retrieve_by_keywords", lambda outline, top_n=5: [])

    assert retriever.retrieve_relevant_lore({"summary": "主角进入秘境"}) == ""
    assert seen and "主角进入秘境" in seen[0]
