"""开篇总章数归一化：字符串、非法值与非正数不得破坏阶段判断。"""

import pytest


class TestOpeningChapterTotalNormalization:
    @pytest.mark.parametrize("total", ["100", "20章", "未知", None, 0, -2])
    def test_phase_and_membership_do_not_crash_on_non_numeric_plan_values(self, total):
        from core.opening_chapter_engine import OpeningChapterEngine

        engine = OpeningChapterEngine()
        phase = engine.get_opening_phase(1, 1, total_chapters=total)
        assert phase in {"core_opening", "extended_opening", "non_opening"}
        assert isinstance(engine.is_opening_chapter(1, 1, total_chapters=total), bool)

    def test_numeric_string_matches_equivalent_int(self):
        from core.opening_chapter_engine import OpeningChapterEngine

        engine = OpeningChapterEngine()
        assert engine.get_opening_phase(1, 1, total_chapters="100") == engine.get_opening_phase(
            1, 1, total_chapters=100
        )

    @pytest.mark.parametrize("chapter", ["1", "20章", None])
    def test_chapter_number_is_normalized_across_public_entrypoints(self, chapter):
        from core.opening_chapter_engine import OpeningChapterEngine

        engine = OpeningChapterEngine()
        normalized = 1 if chapter is not None and str(chapter).startswith("1") else 20 if chapter else 0
        calls = [
            lambda value: engine.is_opening_chapter(value, 1, total_chapters=100),
            lambda value: engine.get_opening_phase(value, 1, total_chapters=100),
            lambda value: engine.build_retention_guidance(value, 1, total_chapters=100),
            lambda value: engine.build_opening_iron_rules(value, 1, total_chapters=100),
            lambda value: engine.get_opening_score_checklist(value, 1, total_chapters=100),
            lambda value: engine.get_opening_checklist(value, 1, total_chapters=100),
        ]
        for call in calls:
            assert call(chapter) == call(normalized)
