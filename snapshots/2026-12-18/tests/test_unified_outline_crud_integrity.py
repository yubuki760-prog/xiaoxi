from __future__ import annotations

import math

import pytest

from core.unified_outline_pipeline import UnifiedOutlinePipeline


@pytest.fixture
def pipe(tmp_path):
    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(str(tmp_path / "outline_proj")) is True
    outline = pipeline.create_outline(outline_id="o1", title="书", total_chapters=10)
    assert outline is not None
    return pipeline


@pytest.mark.parametrize("value", [True, False, 1.9, math.nan, math.inf, 10**1000, {}, []])
def test_update_total_chapters_uses_create_normalization(pipe, value):
    updated = pipe.update_outline("o1", total_chapters=value)

    assert updated is not None
    assert updated["total_chapters"] == 0


@pytest.mark.parametrize("value", [-5, "bad", None])
def test_invalid_words_count_update_is_zero(pipe, value):
    updated = pipe.update_outline("o1", words_per_chapter=value)

    assert updated is not None
    assert updated["words_per_chapter"] == 0


def test_valid_numeric_update_is_preserved(pipe):
    updated = pipe.update_outline("o1", total_chapters="120", words_per_chapter=3000)

    assert updated is not None
    assert updated["total_chapters"] == 120
    assert updated["words_per_chapter"] == 3000
