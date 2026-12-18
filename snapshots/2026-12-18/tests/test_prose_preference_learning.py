"""N8：显式 opt-in 的项目级抽象偏好；不跨书、不自动学习、不复制整章。"""
from __future__ import annotations

import json

from core.prose_preference_learning import (
    MAX_EXCERPT_CHARS,
    clear_project,
    delete_preference,
    disable_preference,
    list_preferences,
    preferences_path,
    remember_preference,
    render_preference_context,
)
from core.prose_preference_policy import ProseSettings

ENABLED = {"project_learning": True}


def _remember(project, **changes):
    values = {
        "settings": ENABLED,
        "remember": True,
        "choice": "用动作承接情绪，不追加重复解释",
        "scene": "动作后",
        "chapter": 12,
        "source": "user_remembered",
        "candidate_hash": "candidate-hash-123",
        "original_excerpt": "他握紧拳，心里十分愤怒，久久不能平静。",
        "revised_excerpt": "他握紧拳，指节发白。",
    }
    values.update(changes)
    return remember_preference(project, **values)


def test_learning_is_off_by_default_and_requires_both_gates(tmp_path):
    assert _remember(tmp_path, settings=ProseSettings()) is None
    assert _remember(tmp_path, settings=ENABLED, remember=False) is None
    assert _remember(tmp_path, settings=None) is None
    assert _remember(tmp_path, remember="yes") is None
    assert remember_preference(tmp_path, choice="缺少 settings", remember=True) is None
    assert list_preferences(tmp_path) == []
    initial_path = preferences_path(tmp_path)
    assert initial_path is not None
    assert not initial_path.exists()


def test_missing_project_has_no_preference_storage():
    assert _remember(None) is None
    assert _remember("") is None
    none_path = preferences_path(None)
    assert none_path is None
    assert list_preferences(None) == []
    assert render_preference_context(None) == ""


def test_explicit_remember_stores_choice_source_and_time(tmp_path):
    entry = _remember(tmp_path)
    assert entry is not None
    assert entry["id"]
    assert entry["enabled"] is True
    assert entry["choice"] == "用动作承接情绪，不追加重复解释"
    assert entry["scene"] == "动作后"
    assert entry["chapter"] == 12
    assert entry["source"] == "user_remembered"
    assert entry["created_at"]
    assert entry["candidate_hash"] == "candidate-hash-123"


def test_explicit_remember_persists_hash_and_renders(tmp_path):
    entry = _remember(tmp_path)
    assert entry is not None
    path = tmp_path / "system" / "prose_preferences.jsonl"
    assert path == preferences_path(tmp_path)
    stored = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert stored["choice"] == entry["choice"]
    assert stored["candidate_hash"] == "candidate-hash-123"
    assert len(stored["original_excerpt"]) <= MAX_EXCERPT_CHARS
    assert entry["id"] in render_preference_context(tmp_path, chapter=12)


def test_project_preference_lists_are_isolated(tmp_path):
    project_a = tmp_path / "A"
    project_b = tmp_path / "B"
    a = _remember(project_a, choice="A 的抽象选择", scene="战斗", chapter=12)
    _remember(project_a, choice="A 的另一章选择", scene="对话", chapter=13)
    _remember(project_b, choice="B 的抽象选择", scene="战斗", chapter=12)

    assert a is not None
    assert len(list_preferences(project_a)) == 2
    assert len(list_preferences(project_b)) == 1
    assert list_preferences(tmp_path / "empty") == []


def test_preference_rendering_respects_chapter_scene_and_project(tmp_path):
    project_a = tmp_path / "A"
    project_b = tmp_path / "B"
    _remember(project_a, choice="A 的抽象选择", scene="战斗", chapter=12)
    _remember(project_a, choice="A 的另一章选择", scene="对话", chapter=13)
    _remember(project_b, choice="B 的抽象选择", scene="战斗", chapter=12)

    block = render_preference_context(project_a, chapter=12, scene="战斗")
    assert "A 的抽象选择" in block
    assert "A 的另一章选择" not in block
    assert "B 的抽象选择" not in block
    assert render_preference_context(project_b, chapter=12).count("B 的抽象选择") == 1
    assert render_preference_context(project_b, chapter=99) == ""
    assert render_preference_context(tmp_path / "empty") == ""


def test_disable_and_delete_stop_rendering(tmp_path):
    first = _remember(tmp_path, choice="保留但禁用")
    second = _remember(tmp_path, choice="稍后删除", candidate_hash="hash-2")
    assert first is not None
    assert second is not None

    disabled = disable_preference(tmp_path, first["id"])
    assert disabled is not None
    assert disabled["enabled"] is False
    assert "保留但禁用" not in render_preference_context(tmp_path)
    assert "稍后删除" in render_preference_context(tmp_path)


def test_delete_preference_removes_storage_and_rendering(tmp_path):
    first = _remember(tmp_path, choice="保留但禁用")
    second = _remember(tmp_path, choice="稍后删除", candidate_hash="hash-2")
    assert first is not None
    assert second is not None
    assert disable_preference(tmp_path, first["id"]) is not None
    assert delete_preference(tmp_path, second["id"]) is True
    remaining = list_preferences(tmp_path)
    assert [item["id"] for item in remaining] == [first["id"]]
    assert render_preference_context(tmp_path) == ""
    assert delete_preference(tmp_path, "missing-id") is False


def test_clear_only_target_project(tmp_path):
    project_a = tmp_path / "A"
    project_b = tmp_path / "B"
    _remember(project_a)
    b = _remember(project_b, choice="B 保留")
    assert b

    assert clear_project(project_a) is True
    assert list_preferences(project_a) == []
    cleared_path = preferences_path(project_a)
    assert cleared_path is not None
    assert not cleared_path.exists()
    assert "B 保留" in render_preference_context(project_b)
    assert clear_project(project_a) is False
    assert clear_project(None) is False


def test_corrupt_lines_are_skipped_and_not_rewritten_on_read(tmp_path):
    entry = _remember(tmp_path)
    path = preferences_path(tmp_path)
    assert path is not None
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{broken json\n[1, 2, 3]\n{"id": "missing-choice"}\n')
    before = path.read_bytes()

    assert len(list_preferences(tmp_path)) == 1
    block = render_preference_context(tmp_path)
    assert entry["choice"] in block
    assert path.read_bytes() == before

    assert delete_preference(tmp_path, entry["id"]) is True
    after = path.read_text(encoding="utf-8")
    assert "{broken json" in after
    assert '{"id": "missing-choice"}' in after
    assert list_preferences(tmp_path) == []


def test_legacy_preference_storage_shape_and_none_task_id(tmp_path, monkeypatch):
    from core.preference_learner import PreferenceLearner

    monkeypatch.setattr("core.preference_learner.TASK_TRACKING_DIR", str(tmp_path))
    monkeypatch.setattr("core.preference_learner.KNOWLEDGE_BASE_DIR", str(tmp_path))
    messages = []

    def log(msg, level="INFO"):
        messages.append((level, msg))

    learner = PreferenceLearner(log_callback=log)
    permanent = tmp_path / "permanent_preferences.json"
    learner.permanent_prefs_file = str(permanent)
    permanent.write_text("{}", encoding="utf-8")

    assert learner._load_permanent_preferences() == []
    assert list(tmp_path.glob("permanent_preferences.json.corrupted_*.bak"))
    assert any(level == "WARN" and "结构损坏" in msg for level, msg in messages)
    assert learner.save_preference({"preference_content": "无任务偏好"}, None)
    assert list((tmp_path / "temporary_preferences").glob("pref_global_temp_*.json"))
