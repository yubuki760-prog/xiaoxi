"""读者状态历史坏值不得产生 NaN 或中断整章健康计算。"""
from __future__ import annotations

import math

from core.reader_engagement_models import (
    EngagementCurve,
    EngagementProfile,
    ReaderState,
)


def test_get_dimension_bad_saved_value_uses_neutral_default():
    profile = EngagementProfile(dimensions={"CURIOSITY_LEVEL": None})
    assert profile.get_dimension("CURIOSITY_LEVEL") == 0.5
    profile.dimensions["CURIOSITY_LEVEL"] = float("nan")
    assert profile.get_dimension("CURIOSITY_LEVEL") == 0.5


def test_set_dimension_rejects_non_finite_without_nan_overall():
    profile = EngagementProfile()
    profile.set_dimension("CURIOSITY_LEVEL", float("inf"))
    assert profile.get_dimension("CURIOSITY_LEVEL") == 0.5
    assert math.isfinite(profile.overall_engagement)
    profile.set_dimension("CURIOSITY_LEVEL", 2)
    assert profile.get_dimension("CURIOSITY_LEVEL") == 1.0


def test_overall_recalc_with_bad_dimensions_is_finite():
    profile = EngagementProfile(dimensions={"FATIGUE_ESTIMATE": "bad"})
    profile._recalc_overall()
    assert math.isfinite(profile.overall_engagement)


def test_reader_health_bad_fields_use_safe_defaults():
    state = ReaderState(attention_level=None, fatigue_level=float("nan"))
    health = state.get_overall_health()
    assert math.isfinite(health)
    assert 0.0 <= health <= 1.0


def test_positive_emotion_keywords_are_unique_and_counted_once():
    from core.reader_engagement_constants import POSITIVE_EMOTION_WORDS
    from core.reader_engagement_text_helpers import _count_keyword_hits

    assert len(POSITIVE_EMOTION_WORDS) == len(set(POSITIVE_EMOTION_WORDS))
    assert _count_keyword_hits("她很感动，也很欣慰。", POSITIVE_EMOTION_WORDS) == 2


def test_curve_from_dict_skips_bad_points_not_whole_chapter():
    curve = EngagementCurve.from_dict({
        "chapter_num": 3,
        "points": [
            {"segment_index": 0, "engagement_score": 0.8},
            None,
            {"segment_index": 1, "unknown_field": "still valid"},
        ],
        "average_engagement": None,
    })
    assert [point.segment_index for point in curve.points] == [0, 1]
    assert curve.average_engagement == 0.5
