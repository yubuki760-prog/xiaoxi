"""Legacy LLM learning data must not corrupt the next scoring round."""

from __future__ import annotations

import json
from typing import Any

from core.llm_learning_engine import LLMLearningEngine
from core.stock_prediction_learning import StockPredictionLearningTracker


def test_compact_records_skips_bad_rows_and_honors_zero_limit(tmp_path):
    engine = LLMLearningEngine(tmp_path)
    rows: list[Any] = [
        None,
        "bad-row",
        {"ticker": "000001", "correct": 1, "actual_pct": 2.5},
        {"ticker": "000002", "correct": 0},
    ]

    compact = engine._compact_records(rows, max_records=1)
    empty = engine._compact_records(rows, max_records=0)
    negative = engine._compact_records(rows, max_records=-3)

    assert [row["ticker"] for row in compact] == ["000002"]
    assert empty == []
    assert negative == []


def test_load_latest_insights_ignores_non_mapping_history_entries(tmp_path):
    engine = LLMLearningEngine(tmp_path)
    engine.insights_path.write_text(
        json.dumps({"history": [
            {"feature_weight_adjustments": {"stable": 1.0}, "lesson_summary": "valid"},
            None,
            "broken",
        ]}),
        encoding="utf-8",
    )

    latest = engine.load_latest_insights()

    assert latest["feature_weight_adjustments"] == {"stable": 1.0}
    assert latest["lesson_summary"] == "valid"
    assert len(latest["history"]) == 1


def test_load_latest_insights_rejects_non_mapping_root(tmp_path):
    engine = LLMLearningEngine(tmp_path)
    engine.insights_path.write_text("[]", encoding="utf-8")

    latest = engine.load_latest_insights()

    assert latest["feature_weight_adjustments"] == {}
    assert latest["history"] == []


def test_sanitize_weights_rejects_non_finite_values(tmp_path):
    engine = LLMLearningEngine(tmp_path)

    weights = engine._sanitize_weights({
        "nan": float("nan"),
        "positive_inf": float("inf"),
        "negative_inf": float("-inf"),
        "invalid": "not-a-number",
        "valid": "1.25",
    })

    assert weights == {"valid": 1.25}


def test_persist_recovers_from_non_mapping_root(tmp_path):
    engine = LLMLearningEngine(tmp_path)
    engine.insights_path.write_text("[]", encoding="utf-8")

    engine._persist({"lesson_summary": "new", "feature_weight_adjustments": {}})

    data = json.loads(engine.insights_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert len(data["history"]) == 1
    assert data["latest_lesson_summary"] == "new"


def test_merge_llm_insights_skips_non_finite_deltas(tmp_path):
    model_path = tmp_path / "stock_prediction_learning_model.json"
    model_path.write_text(
        json.dumps({"feature_weights": {"stable": 1.0}}), encoding="utf-8",
    )
    tracker = StockPredictionLearningTracker.__new__(StockPredictionLearningTracker)
    tracker.learning_path = model_path
    tracker.learning_dir = tmp_path

    model = tracker.merge_llm_insights({
        "lesson_summary": "review",
        "feature_weight_adjustments": {
            "nan": float("nan"),
            "positive_inf": float("inf"),
            "list_value": [0.5],
            "stable": 0.5,
        },
    })

    assert model["feature_weights"] == {"stable": 1.5}


def test_merge_llm_insights_recovers_bad_model_root(tmp_path):
    model_path = tmp_path / "stock_prediction_learning_model.json"
    model_path.write_text("[]", encoding="utf-8")
    tracker = StockPredictionLearningTracker.__new__(StockPredictionLearningTracker)
    tracker.learning_path = model_path
    tracker.learning_dir = tmp_path

    model = tracker.merge_llm_insights({
        "feature_weight_adjustments": {"stable": 0.5},
    })

    assert model["feature_weights"] == {"stable": 0.5}


def test_merge_llm_insights_skips_invalid_existing_weight(tmp_path):
    model_path = tmp_path / "stock_prediction_learning_model.json"
    model_path.write_text(
        json.dumps({"feature_weights": {"broken": "bad", "nan": float("nan")}}),
        encoding="utf-8",
    )
    tracker = StockPredictionLearningTracker.__new__(StockPredictionLearningTracker)
    tracker.learning_path = model_path
    tracker.learning_dir = tmp_path

    model = tracker.merge_llm_insights({
        "feature_weight_adjustments": {"broken": 1.0, "nan": 1.0, "new": 0.25},
    })

    assert model["feature_weights"] == {"broken": 1.0, "nan": 1.0, "new": 0.25}
