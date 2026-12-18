"""新闻会话的零周期/非法参数与空结果报告必须确定且诚实。"""
from __future__ import annotations

from core.news_learning_session import NewsLearningSession


class _Store:
    def ingest_news_items(self, _items):
        return {"success": True, "indexed_count": 0, "total_count": 0}


def _session(tmp_path):
    session = NewsLearningSession(tmp_path, feeds=[], http_session=object())
    session.__dict__["knowledge_store"] = _Store()
    session.__dict__["_persist"] = lambda _report: None
    session.__dict__["_run_cycle"] = lambda _cycle: (_ for _ in ()).throw(
        AssertionError("zero cycles must not fetch")
    )
    return session


def test_max_cycles_zero_returns_without_running(tmp_path):
    report = _session(tmp_path).run(max_cycles=0)
    assert report["cycle_count"] == 0
    assert report["item_count"] == 0
    assert report["success"] is False
    assert "尚未学习到" in report["summary"]


def test_invalid_cycle_and_interval_are_normalized(tmp_path):
    session = _session(tmp_path)
    cycles = []
    session.__dict__["_run_cycle"] = cycles.append

    report = session.run(max_cycles=-1, interval_seconds=-5)

    assert report["cycle_count"] == 1
    assert len(cycles) == 1


def test_empty_or_failed_session_summary_does_not_claim_learning(tmp_path):
    session = _session(tmp_path)
    session.__dict__["_run_cycle"] = lambda _cycle: None
    session.errors.append({"feed": "f", "url": "u", "error": "unavailable"})
    report = session.run(max_cycles=1)

    assert report["success"] is False
    assert report["error_count"] == 1
    assert "尚未学习到" in report["summary"]
    assert "1 个来源" not in report["summary"]
