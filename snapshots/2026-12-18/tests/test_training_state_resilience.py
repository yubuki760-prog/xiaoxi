"""用户训练状态坏结构不得污染写作学习上下文。"""
from __future__ import annotations

import json

from core.training import TrainingManager, UserPreferenceTraining


def test_preferences_object_is_treated_as_empty(tmp_path):
    engine = UserPreferenceTraining(tmp_path)
    engine.preferences_file.write_text(json.dumps({"bad": "shape"}), encoding="utf-8")

    assert engine._read_preferences() == []
    assert engine.get_preference_summary()["total_entries"] == 0


def test_non_dict_preference_rows_are_skipped(tmp_path):
    engine = UserPreferenceTraining(tmp_path)
    engine.preferences_file.write_text(json.dumps([
        "bad",
        {"category": "style", "extracted_values": ["简洁"], "confidence": 0.8},
        {"extracted_values": ["缺类别"]},
    ]), encoding="utf-8")

    summary = engine.get_preference_summary()

    assert summary["total_entries"] == 1
    assert set(summary["categories"]) == {"style"}


def test_feedback_and_derived_rules_require_lists(tmp_path):
    engine = UserPreferenceTraining(tmp_path)
    engine.feedback_file.write_text(json.dumps({"bad": True}), encoding="utf-8")
    engine.rules_file.write_text(json.dumps({"bad": True}), encoding="utf-8")

    assert engine._read_feedback() == []
    assert engine._read_derived_rules() == []


def test_learning_context_survives_bad_preference_shape(tmp_path):
    manager = TrainingManager(base_dir=tmp_path)
    path = tmp_path / "data" / "user_memory" / "user_preferences.json"
    path.write_text(json.dumps([{"category": "style"}]), encoding="utf-8")

    context = manager.get_learning_context()

    assert "style" in context
    assert manager.get_preference_summary()["total_entries"] == 1
