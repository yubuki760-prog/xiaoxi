"""知识检索与新闻导入必须容忍单条脏数据和坏报告，不中断整个学习会话。"""
from __future__ import annotations

import json

from core.learned_knowledge_store import LearnedKnowledgeStore


def _store_with_items(tmp_path, items):
    store = LearnedKnowledgeStore(tmp_path)
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(json.dumps({"items": items}), encoding="utf-8")
    return store


def test_search_skips_non_dict_and_bad_keyword_rows(tmp_path):
    store = _store_with_items(tmp_path, [
        None,
        "bad",
        {"title": "连贯", "summary": "章节连贯", "keywords": None},
        {"title": "人物", "summary": "人物塑造", "keywords": ["人物", 123, None]},
    ])

    assert [item["title"] for item in store.search("连贯")] == ["连贯"]
    assert [item["title"] for item in store.search("人物")] == ["人物"]


def test_search_limit_is_bounded_non_negative(tmp_path):
    store = _store_with_items(tmp_path, [{"title": "章节", "summary": "连贯"}])
    assert store.search("章节", limit=0) == []
    assert len(store.search("章节", limit=-1)) == 0
    assert len(store.search("章节", limit="bad")) == 1


def test_ingest_news_report_bad_json_returns_error(tmp_path):
    store = LearnedKnowledgeStore(tmp_path)
    report = tmp_path / "report.json"
    report.write_text("{坏", encoding="utf-8")

    result = store.ingest_news_report(report)

    assert result["success"] is False
    assert result["indexed_count"] == 0
    assert "report" in result["error"] or "json" in result["error"].lower()


def test_ingest_news_report_non_object_or_bad_items_returns_error(tmp_path):
    store = LearnedKnowledgeStore(tmp_path)
    report = tmp_path / "report.json"
    report.write_text("[]", encoding="utf-8")
    result = store.ingest_news_report(report)
    assert result["success"] is False

    report.write_text(json.dumps({"learned_items": "not-a-list"}), encoding="utf-8")
    result = store.ingest_news_report(report)
    assert result["success"] is False
