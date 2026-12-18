"""P395: conflict detection tolerates malformed setting cards.

Corrupt ledger rows must not abort numeric/mutex/timeline checks or produce
``"None"`` entities.  Valid age conflicts and valid card content still register.
LLM is disabled in these tests; no network or model call is made.
"""
from __future__ import annotations

from typing import Any, cast

from core.setting_conflict_engine import (
    LogicalMutexDetector,
    NumericPatternExtractor,
    SettingConflictEngine,
    TimelineConsistencyChecker,
)


def test_numeric_extract_non_text() -> None:
    assert NumericPatternExtractor.extract(cast(Any, None), "甲")["age"] == []
    assert NumericPatternExtractor.extract(cast(Any, 7), cast(Any, None))["age"] == []
    result = NumericPatternExtractor.extract("他今年二十岁", "甲")
    assert isinstance(result, dict)


def test_timeline_bad_cards_do_not_crash() -> None:
    cards: list[Any] = [
        None,
        7,
        {"entity_type": None, "name": "无类型"},
        {"entity_type": "character", "name": None, "summary": None},
        {"entity_type": "character", "name": "甲", "summary": "他20岁。后来30岁。"},
    ]
    conflicts = TimelineConsistencyChecker.check_character_timeline(cards)
    assert len(conflicts) == 1
    assert conflicts[0].involved_entities == ["甲"]


def test_mutex_bad_cards_do_not_crash() -> None:
    cards: list[Any] = [
        None,
        {"name": None, "content": None},
        {"name": "世界", "description": "魔法禁绝"},
        {"name": "甲", "description": "精通魔法"},
    ]
    conflicts = LogicalMutexDetector.detect(cards)
    assert all(conflict.involved_entities for conflict in conflicts)


def test_engine_detect_bad_ledger() -> None:
    engine = SettingConflictEngine(use_llm=False)
    result = engine.detect_conflicts(cast(Any, None))
    assert result["summary"]["total"] == 0
    result = engine.detect_conflicts({"setting_cards": [None, 7, {"name": "甲", "summary": "20岁"}]})
    assert "summary" in result
    assert isinstance(result["rule_based_conflicts"], list)


def test_engine_report_empty_history() -> None:
    engine = SettingConflictEngine(use_llm=False)
    report = engine.get_conflict_report()
    assert isinstance(report, str)
