"""P332: cascade levels reject empty content and malformed task plans safely."""

from __future__ import annotations

import pytest

from core.chapter_generation_cascade import ChapterGenerationCascade


class _Generator:
    def __init__(self, result=None, fallback=None):
        self.result = result
        self.fallback = fallback
        self.calls = []

    def _generate_chapter_content(self, task_id, chapter_num, task_plan, continuation):
        self.calls.append(task_plan)
        return self.result

    def _generate_via_arc_mode(self, task_id, chapter_num, task_plan):
        self.calls.append(task_plan)
        return self.result

    def _generate_fallback_chapter(self, **_kwargs):
        return self.fallback


def _cascade(generator):
    return ChapterGenerationCascade(generator)


def test_compact_none_task_plan_reaches_generator_with_mapping():
    generator = _Generator(result={"success": True, "content": "正文" * 100})
    cascade = _cascade(generator)

    result, error = cascade._level_compact(
        {"task_id": "t", "chapter_num": 1, "task_plan": None}, {},
    )

    assert error is None
    assert result["content"]
    assert generator.calls[0]["_in_cascade"] is True


@pytest.mark.parametrize("level", ["_level_full", "_level_compact", "_level_structured"])
def test_success_with_empty_or_non_string_content_is_not_success(level):
    generator = _Generator(result={"success": True, "content": "   "})
    cascade = _cascade(generator)

    result, error = getattr(cascade, level)(
        {"task_id": "t", "chapter_num": 1, "task_plan": {"arc_outline": [{}]}}, {},
    )

    assert result is None
    assert error and "空正文" in error


def test_non_mapping_generator_result_falls_through():
    cascade = _cascade(_Generator(result="bad"))

    result, error = cascade._level_compact(
        {"task_id": "t", "chapter_num": 1, "task_plan": {}}, {},
    )

    assert result is None
    assert error


def test_rule_based_non_string_content_does_not_count_as_success():
    cascade = _cascade(_Generator(fallback={"text": "x" * 300}))

    result, error = cascade._level_rule_based(
        {"chapter_num": 1, "task_plan": {}}, {},
    )

    assert result is None
    assert error and "内容" in error


def test_make_compact_plan_accepts_non_mapping_and_bad_summaries():
    assert ChapterGenerationCascade._make_compact_task_plan(None) == {"_compact_mode": True}

    compact = ChapterGenerationCascade._make_compact_task_plan({
        "main_character": "主角",
        "previous_summaries": "not-a-list",
        "setting_data": None,
    })

    assert compact["main_character"] == "主角"
    assert compact["previous_summaries"] == "not-a-list"
    assert compact["setting_data"] is None


def test_generate_non_mapping_task_plan_uses_template_not_exception():
    cascade = _cascade(_Generator())

    result = cascade.generate("t", 1, None, start_level="offline")

    assert result.success is True
    assert result.result["is_template"] is True


def test_stats_available_after_construction():
    stats = _cascade(_Generator()).get_stats()
    assert isinstance(stats, dict)
