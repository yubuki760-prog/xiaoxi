"""主题一致性维度的真实提取、持久化与作品隔离回归。"""
from __future__ import annotations

from core.quality_dimension_scoring_mixin import QualityDimensionScoringMixin
from core.thematic_consistency_checker import ThematicConsistencyChecker


def test_quality_dimension_extracts_content_before_analysis(tmp_path, monkeypatch):
    created = []

    def factory(novel_id="", state_dir=None):
        assert state_dir is None
        checker = ThematicConsistencyChecker(novel_id=novel_id, state_dir=tmp_path)
        created.append(checker)
        return checker

    monkeypatch.setattr(
        "core.thematic_consistency_checker.ThematicConsistencyChecker", factory
    )
    engine = object.__new__(QualityDimensionScoringMixin)
    monkeypatch.setattr(engine, "project_id", "book-a", raising=False)
    monkeypatch.setattr(engine, "_current_task_plan", {}, raising=False)
    monkeypatch.setattr(engine, "_log", lambda *_args, **_kwargs: None, raising=False)
    content = "危机与战斗接连出现，威胁和阴谋笼罩众人。" * 8

    enhanced = {}
    engine._dim_thematic_consistency(enhanced, content, 1)

    assert created[0].get_chapter_themes(1)
    assert list(tmp_path.glob("*.json"))
    revived = ThematicConsistencyChecker(novel_id="book-a", state_dir=tmp_path)
    assert revived.get_chapter_themes(1) == created[0].get_chapter_themes(1)


def test_theme_state_is_isolated_by_novel_and_reloadable(tmp_path):
    first = ThematicConsistencyChecker(novel_id="book-a", state_dir=tmp_path)
    second = ThematicConsistencyChecker(novel_id="book-b", state_dir=tmp_path)
    first.detect_themes_from_content("危机 战斗 威胁 阴谋" * 5, 1)
    second.detect_themes_from_content("温暖 感动 幸福 喜悦" * 5, 1)

    reopened_a = ThematicConsistencyChecker(novel_id="book-a", state_dir=tmp_path)
    reopened_b = ThematicConsistencyChecker(novel_id="book-b", state_dir=tmp_path)

    assert "冲突升级" in reopened_a.get_chapter_themes(1)
    assert "情感表达" in reopened_b.get_chapter_themes(1)
    assert reopened_a.get_chapter_themes(1) != reopened_b.get_chapter_themes(1)


def test_repeated_chapter_inspection_does_not_inflate_frequency(tmp_path):
    checker = ThematicConsistencyChecker(novel_id="book-a", state_dir=tmp_path)
    content = "危机 战斗 威胁 阴谋" * 5

    checker.detect_themes_from_content(content, 1)
    checker.detect_themes_from_content(content, 1)

    assert checker._theme_frequency["冲突升级"] == 1
    revived = ThematicConsistencyChecker(novel_id="book-a", state_dir=tmp_path)
    assert revived._theme_frequency["冲突升级"] == 1
