"""离线章节兜底不得把短模板或异常占位伪装成可用正文。"""

import pytest

from core.offline_fallback_engine import OfflineChapterGenerator


def test_implicit_call_cannot_use_template_even_with_long_summary():
    summary = "林越核对三份证据并确认下一场比赛的顺序。" * 8
    with pytest.raises(PermissionError, match="requires_explicit_opt_in"):
        OfflineChapterGenerator.generate_chapter(
            1, {"main_character": "林越"}, {"title": "第一章", "summary": summary},
        )


def test_default_template_below_contract_is_explicitly_unusable():
    with pytest.raises(ValueError, match="offline_chapter_too_short"):
        OfflineChapterGenerator.generate_chapter(1, {}, {}, allow_template_draft=True)


def test_long_outline_summary_cannot_mask_short_generated_prose():
    summary = "林越核对三份证据并确认下一场比赛的顺序。" * 8
    with pytest.raises(ValueError, match="offline_chapter_too_short"):
        OfflineChapterGenerator.generate_chapter(
            1, {"main_character": "林越"}, {"title": "第一章", "summary": summary},
            allow_template_draft=True,
        )


def test_unexpected_input_error_does_not_return_short_success():
    error = "broken plan"

    class BrokenPlan(dict):
        def get(self, *_args, **_kwargs):
            raise RuntimeError(error)

    with pytest.raises(RuntimeError, match=error):
        OfflineChapterGenerator.generate_chapter(1, BrokenPlan(), {}, allow_template_draft=True)
