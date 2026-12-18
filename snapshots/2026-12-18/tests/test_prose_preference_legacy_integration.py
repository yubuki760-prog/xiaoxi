"""偏好存储兼容、真实章节提示、跨项目迁移与长度边界回归。"""
from __future__ import annotations

from tests.test_prose_preference_learning import (
    MAX_EXCERPT_CHARS,
    _remember,
    delete_preference,
    list_preferences,
    preferences_path,
)


def test_legacy_temp_preference_lookup_and_clear_use_sanitized_task_id(tmp_path, monkeypatch):
    from core.preference_learner import PreferenceLearner

    monkeypatch.setattr("core.preference_learner.TASK_TRACKING_DIR", str(tmp_path))
    monkeypatch.setattr("core.preference_learner.KNOWLEDGE_BASE_DIR", str(tmp_path))
    learner = PreferenceLearner()
    task_id = "../../任务/A"
    pref = {"is_permanent": False, "preference_type": "style", "preference_content": "克制"}

    learner.save_preference(pref, task_id)

    stored = learner.get_preferences_for_task(task_id)
    assert len(stored) == 1
    assert stored[0]["task_id"]
    assert "/" not in stored[0]["task_id"]
    assert ".." not in stored[0]["task_id"]
    assert learner.clear_temporary_preferences(task_id) == 1
    assert learner.get_preferences_for_task(task_id) == []


def test_temp_preference_prefix_does_not_match_longer_task_id(tmp_path, monkeypatch):
    from core.preference_learner import PreferenceLearner

    monkeypatch.setattr("core.preference_learner.TASK_TRACKING_DIR", str(tmp_path))
    monkeypatch.setattr("core.preference_learner.KNOWLEDGE_BASE_DIR", str(tmp_path))
    learner = PreferenceLearner()
    pref = {"is_permanent": False, "preference_type": "style", "preference_content": "克制"}
    learner.save_preference(pref, "a")
    learner.save_preference(dict(pref, preference_content="另一任务"), "a_b")

    assert [item["task_id"] for item in learner.get_preferences_for_task("a")] == ["a"]
    assert learner.clear_temporary_preferences("a") == 1
    remaining = learner.get_preferences_for_task("a_b")
    assert len(remaining) == 1
    assert remaining[0]["preference_content"] == "另一任务"


def test_saved_preference_enters_real_chapter_prompt_block_and_delete_removes_it(tmp_path):
    from core.chapter_generator import ChapterGenerator

    entry = _remember(tmp_path)
    generator = ChapterGenerator()
    parts = []
    generator._bcp_project_guidance({"project_dir": str(tmp_path)}, "都市", parts, 12)
    assert any("作者明确保留的改法" in part and entry["id"] in part for part in parts)

    assert delete_preference(tmp_path, entry["id"]) is True
    after = []
    generator._bcp_project_guidance({"project_dir": str(tmp_path)}, "都市", after, 12)
    assert not any("作者明确保留的改法" in part for part in after)


def test_rebuild_and_cross_project_abstract_migration_require_consent(tmp_path):
    from core.prose_preference_learning import migrate_abstract_preferences, rebuild_preference_index

    source, target = tmp_path / "A", tmp_path / "B"
    _remember(source, original_excerpt="不应跨书复制的原文", candidate_hash="secret-hash")
    assert migrate_abstract_preferences(source, target)["reason"] == "explicit_cross_project_consent_required"
    assert list_preferences(target) == []
    result = migrate_abstract_preferences(source, target, explicit_cross_project_consent=True)
    assert result["copied"] == 1
    assert result["shared_fields"] == ["choice", "scene"]
    migrated = list_preferences(target)[0]
    assert migrated["candidate_hash"] == ""
    assert "不应跨书复制" not in migrated["original_excerpt"]
    assert rebuild_preference_index(target)["enabled"] == 1


def test_long_excerpts_and_choice_are_bounded(tmp_path):
    huge_original = "原" * 5000
    huge_revised = "改" * 5000
    huge_choice = "抽" * 5000
    entry = _remember(
        tmp_path,
        choice=huge_choice,
        original_excerpt=huge_original,
        revised_excerpt=huge_revised,
    )
    assert entry is not None
    assert len(entry["choice"]) <= MAX_EXCERPT_CHARS
    assert len(entry["original_excerpt"]) <= MAX_EXCERPT_CHARS
    assert len(entry["revised_excerpt"]) <= MAX_EXCERPT_CHARS

    path = preferences_path(tmp_path)
    assert path is not None
    raw = path.read_text(encoding="utf-8")
    assert huge_original not in raw
    assert huge_revised not in raw
    assert huge_choice not in raw
    assert len(raw) < 3 * MAX_EXCERPT_CHARS + 2000
