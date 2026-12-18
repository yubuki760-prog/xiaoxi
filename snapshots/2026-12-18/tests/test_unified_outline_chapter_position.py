from __future__ import annotations

import math

import pytest

from core.unified_outline_pipeline import UnifiedOutlinePipeline


@pytest.fixture
def pipe(tmp_path):
    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(str(tmp_path / "outline_proj")) is True
    assert pipeline.create_outline(outline_id="o1", title="书") is not None
    return pipeline


@pytest.mark.parametrize("position", [math.nan, math.inf, -math.inf, 10**1000, {}, []])
def test_invalid_position_falls_back_to_append_without_crashing(pipe, position):
    chapter = pipe.add_chapter("o1", {"title": "新章"}, position=position)

    assert chapter is not None
    assert chapter["chapter_num"] == 1
    assert len(pipe.list_chapters("o1")) == 1


def test_boolean_and_float_positions_are_normalized_safely(pipe):
    assert pipe.add_chapter("o1", {"title": "一"}, position=True)["chapter_num"] == 1
    assert pipe.add_chapter("o1", {"title": "二"}, position=2.0)["chapter_num"] == 2
    assert pipe.add_chapter("o1", {"title": "三"}, position=1.9)["chapter_num"] == 1
    titles = [chapter["title"] for chapter in pipe.list_chapters("o1")]
    assert titles == ["三", "一", "二"]


def test_huge_position_is_clamped_to_end(pipe):
    pipe.add_chapter("o1", {"title": "一"})

    chapter = pipe.add_chapter("o1", {"title": "二"}, position=10**9)

    assert chapter is not None
    assert [item["title"] for item in pipe.list_chapters("o1")] == ["一", "二"]
