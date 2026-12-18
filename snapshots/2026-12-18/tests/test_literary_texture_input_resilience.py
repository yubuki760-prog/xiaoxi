"""P343: texture analysis handles empty/non-string content and non-finite scores."""

from __future__ import annotations

import math

import pytest

from core.literary_texture_analysis_mixin import LiteraryTextureAnalysisMixin


def _analyzer():
    analyzer = LiteraryTextureAnalysisMixin()
    analyzer._sensory_keywords = {"视觉": ["光"], "听觉": ["声"]}
    return analyzer


@pytest.mark.parametrize("method", [
    "_analyze_sentence_variety",
    "_analyze_paragraph_rhythm",
    "_analyze_vocabulary_richness",
    "_analyze_sensory_distribution",
    "_analyze_pacing_flow",
])
def test_all_dimensions_accept_none_and_non_string_content(method):
    analyzer = _analyzer()

    for content in (None, 7):
        score, details = getattr(analyzer, method)(content)
        assert isinstance(score, (int, float))
        assert math.isfinite(score)
        assert isinstance(details, dict)


def test_valid_text_still_analyzed():
    analyzer = _analyzer()
    text = "他推门进来。\n\n风声穿过长廊，像有人在低声说话。\n\n她停下，回头。"

    score, details = analyzer._analyze_sentence_variety(text)

    assert details["sentence_count"] >= 2
    assert score > 0


def test_hints_ignore_non_finite_scores():
    analyzer = LiteraryTextureAnalysisMixin()

    hints = analyzer._generate_texture_hints(
        float("nan"), float("inf"), None, 50, 50,
    )

    assert hints
    assert all(isinstance(item, str) for item in hints)
