"""情感弧线项目隔离与 project_dir 传递（自 test_emotional_arc_input_resilience 外移）。"""
from __future__ import annotations

import core.emotional_arc_engine as emotion_module
from core.emotional_arc_engine import EmotionProfile


def test_project_emotion_profiles_are_isolated_and_persisted(tmp_path, monkeypatch):
    monkeypatch.setattr(emotion_module, "_project_instances", {}, raising=False)
    monkeypatch.setattr(emotion_module, "PROFILES_FILE", tmp_path / "global" / "profiles.json")
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    first = emotion_module.get_emotional_arc_engine(project_dir=str(first_dir))
    second = emotion_module.get_emotional_arc_engine(project_dir=str(second_dir))
    monkeypatch.setattr(first, "_publish_emotion_recorded", lambda profile: None)

    first.analyze_chapter_emotion("她忍不住哭了，泪水落下来，心里很难过。", 1)

    assert first is not second
    assert first.get_profile(1) is not None and second.get_profile(1) is None
    first_path = first_dir / "system" / "emotional_arc.json"
    assert first_path.is_file()
    assert not (second_dir / "system" / "emotional_arc.json").exists()
    assert not (tmp_path / "global" / "profiles.json").exists()

    first._profiles.clear()
    first._load_persisted_state()
    assert first.get_profile(1) is not None


def test_project_engine_publishes_scoped_event_with_project_key(tmp_path):
    # GI-20261216-125109：恢复项目内联动——项目实例发布带 project_key 的隔离事件，
    # 由叙事引擎按 project_key 校验分流（core/narrative_phase_linkage），
    # 不再是「完全不发布」的临时封口。
    engine = emotion_module.get_emotional_arc_engine(project_dir=str(tmp_path))
    published = []

    class Bus:
        def publish(self, *args, **kwargs):
            published.append((args, kwargs))

    engine._event_bus = Bus()
    engine._publish_emotion_recorded(EmotionProfile(chapter_num=1))
    assert len(published) == 1
    _, kwargs = published[0]
    assert kwargs["project_key"] == str(tmp_path)
    assert kwargs["project_key"] != ""
    assert kwargs["chapter_num"] == 1


def test_reset_clears_cached_project_instances(tmp_path, monkeypatch):
    import core.emotional_arc_engine as emotion_module

    monkeypatch.setattr(emotion_module, "_project_instances", {})
    instance = emotion_module.get_emotional_arc_engine(project_dir=str(tmp_path))
    monkeypatch.setattr(instance, "clear_all_data", lambda: None)

    emotion_module.reset_emotional_arc_engine()

    assert emotion_module._project_instances == {}


def test_writing_planner_passes_project_dir_to_emotion_engine(tmp_path, monkeypatch):
    import core.emotional_arc_engine as emotion_module
    from core.chapter_writing_planner import ChapterWritingPlanner

    planner = ChapterWritingPlanner.__new__(ChapterWritingPlanner)
    planner._emotion_arc_engine = None
    planner.project_dir = str(tmp_path)
    captured = []
    sentinel = object()

    def fake_factory(log_callback=None, *, project_dir=None):
        captured.append(project_dir)
        return sentinel

    monkeypatch.setattr(emotion_module, "get_emotional_arc_engine", fake_factory)

    assert planner._get_emotion_arc_engine() is sentinel
    assert captured == [str(tmp_path)]


def test_quality_emotion_dimension_passes_project_dir(tmp_path, monkeypatch):
    import core.emotional_arc_engine as emotion_module
    from core.quality_dimension_scoring_mixin import QualityDimensionScoringMixin

    class FakeEngine:
        def analyze_chapter_emotion(self, content, chapter):
            return object()

        def detect_emotion_fatigue(self, exempt_checker):
            return []

    class Host(QualityDimensionScoringMixin):
        def __init__(self):
            self._current_task_plan = {"project_dir": str(tmp_path)}
            self.logs = []

        def _log(self, *args, **kwargs):
            self.logs.append((args, kwargs))

    captured = []

    def fake_factory(log_callback=None, *, project_dir=None):
        captured.append(project_dir)
        return FakeEngine()

    monkeypatch.setattr(emotion_module, "get_emotional_arc_engine", fake_factory)
    host = Host()
    enhanced = {}
    host._dim_emotion_arc(enhanced, "她哭了", 1)

    assert captured == [str(tmp_path)]
    assert enhanced["emotion_arc"]["score"] == 85
    assert host.logs == []
