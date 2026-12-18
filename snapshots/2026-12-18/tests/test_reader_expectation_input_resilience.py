"""P377: 读者预期模型、存档恢复与章节分析对坏输入安全。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from core.reader_expectation_engine import (
    ExpectationCycle,
    ExpectationModel,
    ReaderExpectationEngine,
    SubversionPlan,
)


@pytest.fixture
def engine(tmp_path: Path):
    ReaderExpectationEngine.reset_instance_for_test()
    instance = ReaderExpectationEngine(persistence_dir=tmp_path)
    yield instance
    ReaderExpectationEngine.reset_instance_for_test()


def test_model_from_dict_defaults_and_bad_enums() -> None:
    model = ExpectationModel.from_dict({
        "model_id": "m1", "chapter_num": 1, "expectation_type": "bad",
        "confidence": "bad", "source_clues": None,
    })
    assert model.expectation_type.value == "plot"
    assert model.confidence == 0.5
    assert model.source_clues == []
    with pytest.raises((KeyError, TypeError, ValueError)):
        ExpectationModel.from_dict(None)


def test_load_keeps_valid_rows_and_skips_corrupt_ones(tmp_path: Path) -> None:
    data_file = tmp_path / "reader_expectation_data.json"
    data_file.write_text(json.dumps({
        "expectations": {
            "good": {"model_id": "good", "chapter_num": 1},
            "bad": {"model_id": "bad", "chapter_num": 2, "expectation_type": "unknown"},
        },
        "subversion_plans": {"bad": None},
        "transcendence_plans": [],
        "cycles": {"bad": {"cycle_id": "c", "expectation": None}},
        "chapter_expectations": {"not-int": ["x"], "3": ["good"]},
    }), encoding="utf-8")
    ReaderExpectationEngine.reset_instance_for_test()
    instance = ReaderExpectationEngine(persistence_dir=tmp_path)
    assert set(instance._expectations) == {"good", "bad"}
    assert instance._expectations["bad"].expectation_type.value == "plot"
    assert instance._chapter_expectations.get(3) == ["good"]
    assert instance._cycles == {}
    ReaderExpectationEngine.reset_instance_for_test()


def test_model_expectation_normalizes_context_and_chapter(engine: ReaderExpectationEngine) -> None:
    model = engine.model_expectation(None, None)
    assert model.chapter_num == 0
    assert model.source_clues == []
    model = engine.model_expectation(2, {
        "clues": [None, "线索"], "prev_events": [None, "发现秘密"],
        "character_states": {"甲": None, "乙": {"emotion": "愤怒", "goal": None}},
        "theme_hints": [None, "成长"],
    })
    assert model.source_clues == ["线索"]
    assert "秘密" in model.plot_prediction or "真相" in model.plot_prediction
    assert "甲" not in model.character_prediction
    assert model.confidence <= 0.9


def test_cycle_and_staleness_bad_chapters(engine: ReaderExpectationEngine) -> None:
    model = ExpectationModel(model_id="m", chapter_num=1)
    cycle = engine.create_expectation_cycle(model)
    assert engine.advance_cycle_phase(None, None) is None
    engine.advance_cycle_phase(cycle.cycle_id, None)
    engine.advance_cycle_phase(cycle.cycle_id, "bad")
    stale = engine.detect_expectation_staleness(None)
    assert isinstance(stale, list)
    stats = engine.get_stats()
    assert stats["total_cycles"] == 1


def test_evaluation_and_evolution_survive_bad_text(engine: ReaderExpectationEngine) -> None:
    plan = SubversionPlan(
        plan_id="p", target_expectation_id="m", chapter_num=1,
        subversion_description="转折", expected_reader_reaction="惊讶",
    )
    result = engine.evaluate_subversion_quality(plan, None)
    assert 0 <= result["overall_effectiveness"] <= 1
    assert engine.track_expectation_evolution() == []


def test_suggestions_and_stats_survive_bad_chapter_and_effectiveness(engine: ReaderExpectationEngine) -> None:
    cycle = engine.create_expectation_cycle(ExpectationModel(model_id="m", chapter_num=1))
    cycle.overall_effectiveness = cast(Any, "bad")
    assert isinstance(engine.get_expectation_suggestions(None), list)
    assert engine.get_stats()["average_effectiveness"] == 0.0


def test_cycle_from_dict_rejects_bad_nested_payload() -> None:
    with pytest.raises((KeyError, TypeError, ValueError)):
        ExpectationCycle.from_dict({"cycle_id": "c", "expectation": None})
