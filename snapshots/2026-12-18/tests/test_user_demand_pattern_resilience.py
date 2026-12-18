"""P363: 需求摘要、历史统计与模式分析对坏持久化行安全。"""
from __future__ import annotations

import threading

import pytest

from core.user_demand_analysis_mixin import DemandPatternAnalysisMixin
from core.user_demand_models import DemandContext, DemandType, ParsedDemand

ERR_BAD_PROMPT = "bad prompt type"


class _Parser(DemandPatternAnalysisMixin):
    def __init__(self, history=None):
        self._inner_lock = threading.RLock()
        self._demand_history = history if history is not None else {}
        self._demand_counter = 0
        self._storage_dir = None
        self.saved = 0
        self.events = []
        self.parse_error_for_non_str = True

    def _save_history(self):
        self.saved += 1

    def _save_demand(self, demand):
        self.saved += 1

    def _emit_event(self, name, **kwargs):
        self.events.append((name, kwargs))

    def _save_learning_weights(self):
        self.saved += 1

    def parse_demand(self, prompt, current_state=None):
        if self.parse_error_for_non_str and not isinstance(prompt, str):
            raise TypeError(ERR_BAD_PROMPT)
        return ParsedDemand(raw_prompt=prompt, normalized_prompt=prompt)


def _demand(**changes):
    demand = ParsedDemand(
        demand_type=DemandType.CUSTOM_PLOT,
        normalized_prompt="继续",
        plot_description="剧情",
        scene_description="场景",
        target_genre="玄幻",
        target_settings=["沉稳"],
        context=DemandContext(current_genre="都市"),
        demand_types=["a", "b", "c"],
        is_combined=True,
    )
    for key, value in changes.items():
        setattr(demand, key, value)
    return demand


@pytest.mark.parametrize(
    "demand",
    [
        _demand(demand_type=None),
        _demand(normalized_prompt=None, plot_description=None),
        _demand(plot_description=None),
        _demand(scene_description=None),
        _demand(rewrite_scope=None),
        _demand(context=None),
        _demand(target_settings=[None, 7, "沉稳"]),
        _demand(deletion_targets=None, demand_type=DemandType.SETTING_DELETION),
        _demand(target_genre="玄幻", context=None, demand_type=DemandType.GENRE_SHIFT),
        _demand(demand_types=None),
    ],
)
def test_summary_and_clarification_bad_optional_fields(demand):
    parser = _Parser()
    assert isinstance(parser.get_demand_summary(demand), str)
    questions = parser.suggest_demand_clarification(demand)
    assert isinstance(questions, list)
    assert len(questions) <= 5
    assert all(isinstance(question, str) for question in questions)


def test_empty_summary_and_batch_bad_prompts():
    parser = _Parser()
    assert parser.get_demand_summary(None) == "空需求"
    results = parser.parse_batch_demands([None, 7, "正常"], {})
    assert len(results) == 3
    assert results[0].status.value == "failed"
    assert results[0].raw_prompt == ""
    assert results[2].raw_prompt == "正常"


def test_statistics_skips_corrupt_rows_and_outcomes():
    parser = _Parser({
        "a": {"demand_type": "custom_plot", "complexity": "simple", "outcome": {"success": True}},
        "b": {"demand_type": "word_count", "outcome": "bad"},
        "bad_none": None,
        "bad_list": [],
    })
    stats = parser.get_demand_statistics()
    assert stats["total_demands"] == 2
    assert stats["type_distribution"] == {"custom_plot": 1, "word_count": 1}
    assert stats["success_rate"] == {"custom_plot": 1.0}
    assert len(stats["recent_trends"]) == 2


def test_history_demands_bad_rows_and_type():
    parser = _Parser({
        "a": None,
        "b": {"demand_type": None},
        "c": {"demand_type": "genre_shift", "raw_prompt": "换题材"},
    })
    demands = parser._history_demands()
    assert len(demands) == 2
    assert demands[-1].demand_type == DemandType.GENRE_SHIFT


def test_pattern_stats_ignore_bad_demands_and_mixed_word_counts():
    valid = _demand(target_word_count=3000)
    other = _demand(target_word_count="5000")
    bad = _demand(target_word_count="bad")
    stats = _Parser._demand_pattern_stats([None, 7, valid, other, bad])
    assert stats["frequent_types"] == [{"type": "custom_plot", "count": 3}]
    assert stats["preferred_word_counts"] == [3000, 5000]
    assert stats["avg_complexity"] >= 1.0


def test_analyze_does_not_mutate_empty_caller_list():
    history = {"a": {"demand_type": "continuation", "timestamp": "2026-01-01"}}
    parser = _Parser(history)
    source = []
    parser.analyze_demand_pattern(source)
    assert source == []


def test_cleanup_bad_limit_and_corrupt_rows():
    parser = _Parser({
        "a": {"timestamp": "2026-01-01"},
        "b": None,
        "c": {"timestamp": "2026-01-03"},
    })
    removed = parser.cleanup_old_history(max_records="bad")
    assert removed == 0
    removed = parser.cleanup_old_history(max_records=1)
    assert removed == 2
    assert set(parser._demand_history) == {"c"}


def test_record_history_bad_enums_still_persists():
    parser = _Parser()
    demand = _demand(demand_type=None, complexity=None, confidence=None)
    parser.record_demand_history(demand, None)
    assert len(parser._demand_history) == 1
    row = next(iter(parser._demand_history.values()))
    assert row["demand_type"] == "unknown"
    assert row["complexity"] == "unknown"
    assert row["result"] is None


def test_merge_filters_bad_rows_before_conflict_detection():
    parser = _Parser()
    assert parser.merge_conflicting_demands(None) == []
    valid = _demand()
    assert parser.merge_conflicting_demands([None, 7, valid]) == [valid]
