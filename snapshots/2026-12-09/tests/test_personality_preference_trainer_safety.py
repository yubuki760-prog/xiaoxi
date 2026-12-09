"""最早批次人格训练器的偏好档案保护契约。"""
from __future__ import annotations

import json

from core.personality_preference_trainer import PersonalityPreferenceTrainer


def _trainer(tmp_path):
    trainer = PersonalityPreferenceTrainer(tmp_path)
    trainer._llm_analyze_personality = lambda *args, **kwargs: None
    return trainer


def _train(tmp_path):
    return _trainer(tmp_path).train_from_preferences("我喜欢写作")


def test_corrupt_personality_file_is_backed_up_before_rewrite(tmp_path):
    target = tmp_path / "knowledge_base" / "personality.json"
    target.parent.mkdir(parents=True)
    target.write_text("{BROKEN-USER-PREFERENCES", encoding="utf-8")

    result = _train(tmp_path)

    assert result["success"] is True
    backups = list(target.parent.glob("personality.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "{BROKEN-USER-PREFERENCES"
    assert json.loads(target.read_text(encoding="utf-8"))["user_preferences"]


def test_non_object_personality_file_is_preserved(tmp_path):
    target = tmp_path / "knowledge_base" / "personality.json"
    target.parent.mkdir(parents=True)
    target.write_text('["not", "an", "object"]', encoding="utf-8")

    _train(tmp_path)

    backups = list(target.parent.glob("personality.json.corrupt-*"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8")) == ["not", "an", "object"]
    assert isinstance(json.loads(target.read_text(encoding="utf-8")), dict)


def test_existing_user_preferences_are_not_discarded(tmp_path):
    target = tmp_path / "knowledge_base" / "personality.json"
    target.parent.mkdir(parents=True)
    original = {"base": {"name": "筱溪"}, "user_preferences": {"language": "zh-CN"}}
    target.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")

    _train(tmp_path)

    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["user_preferences"]["language"] == "zh-CN"
    assert "trained_from_daily_preferences" in data["user_preferences"]
    assert not list(target.parent.glob("personality.json.corrupt-*"))
