"""人格训练不得让坏标签/爱好污染画像，也不得把空LLM结果标成已分析。"""
from __future__ import annotations

from core.personality_preference_trainer import PersonalityPreferenceTrainer


def test_refined_interests_filter_non_strings_and_empty_values(tmp_path):
    trainer = PersonalityPreferenceTrainer(tmp_path)
    trainer.__dict__["_llm_analyze_personality"] = lambda *_args: {
        "refined_interests": [None, 123, "  ", "写作"],
    }

    profile, used = trainer._build_trained_profile("", ["阅读"], "")

    assert profile["interests"] == ["写作"]
    assert used is True


def test_empty_llm_dict_is_not_reported_as_llm_analysis(tmp_path):
    trainer = PersonalityPreferenceTrainer(tmp_path)
    trainer.__dict__["_llm_analyze_personality"] = lambda *_args: {}

    profile, used = trainer._build_trained_profile("本地内容", ["阅读"], "")

    assert profile["interests"] == ["阅读"]
    assert used is False


def test_non_iterable_event_tags_do_not_abort_training(tmp_path, monkeypatch):
    trainer = PersonalityPreferenceTrainer(tmp_path)
    events = [{"content": "事件", "tags": 123}, {"content": "有效", "tags": ["写作"]}]

    class Recorder:
        def __init__(self, _root):
            pass

        def read_events(self, limit=500):
            return events

    monkeypatch.setattr(
        "core.personality_preference_trainer.DailyBehaviorRecorder", Recorder,
    )
    trainer.__dict__["_llm_analyze_personality"] = lambda *_args: None
    writes = []
    trainer.__dict__["_write_json"] = lambda path, data: writes.append((path, data))
    trainer.__dict__["_write_learning_bias"] = lambda *_args: None
    trainer.__dict__["_write_engine_upgrade_compatibility"] = lambda *_args: None
    trainer.__dict__["_merge_existing_personality"] = lambda _profile: None

    result = trainer.train_from_preferences("")

    assert result["success"] is True
    assert result["trained_profile"]["interests"] == ["写作"]
    assert result["evidence"]["llm_analyzed"] is False
