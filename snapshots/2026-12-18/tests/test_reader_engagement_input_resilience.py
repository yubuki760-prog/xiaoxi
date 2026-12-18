"""P361/P362: 读者沉浸估算对坏正文/段落/章节号安全且分数有界。"""
from __future__ import annotations

import math

from core.reader_engagement_estimation_mixin import ReaderEngagementEstimationMixin
from core.reader_engagement_models import EngagementProfile, ReaderState
from core.reader_engagement_text_helpers import (
    _count_keyword_hits,
    _preview_text,
    _split_into_segments,
)


class _Estimator(ReaderEngagementEstimationMixin):
    def __init__(self):
        self._disengagement_risks = {}
        self._engagement_profiles = {}


def test_text_helpers_none_and_non_string():
    assert _split_into_segments(None) == ["（空内容）"]
    assert _split_into_segments(7) == ["（空内容）"]
    assert _preview_text(None) == ""
    assert _count_keyword_hits(None, ["x"]) == 0
    assert _count_keyword_hits("abc", None) == 0
    assert _count_keyword_hits("abc", [None, "a", 3]) == 1


def test_estimators_accept_none_and_bad_segments():
    estimator = _Estimator()
    for method in (
        estimator._estimate_cognitive_load,
        estimator._estimate_emotional_investment,
        estimator._estimate_curiosity_level,
        estimator._estimate_suspense_level,
        estimator._estimate_empathy_level,
        estimator._estimate_immersion_depth,
        estimator._estimate_novelty_level,
        estimator._estimate_tension_perception,
        estimator._estimate_clarity_level,
    ):
        score = method(None, [None, 7, "正常段落"])
        assert isinstance(score, float)
        assert math.isfinite(score)
        assert 0.0 <= score <= 1.0


def test_fatigue_bad_total_chars_and_risk_rows():
    estimator = _Estimator()
    assert 0 <= estimator._estimate_fatigue(None, [None], None) <= 1
    estimator._disengagement_risks["bad"] = None
    assert 0 <= estimator._estimate_fatigue("正文", ["正文"], -5) <= 1


def test_segment_detectors_bad_text_and_length():
    estimator = _Estimator()
    for method in (
        estimator._detect_segment_boredom,
        estimator._detect_segment_confusion,
        estimator._detect_segment_emotional_detachment,
        estimator._detect_segment_info_overload,
    ):
        assert method(None, None) == 0.0
        assert 0 <= method("一段正常文本", "bad") <= 1
    assert 0 <= estimator._detect_segment_exposition(None) <= 1


def test_reader_state_bad_chapter_and_profiles(monkeypatch):
    estimator = _Estimator()
    profile = EngagementProfile()
    state = estimator._generate_reader_state(profile, "bad")
    assert isinstance(state, ReaderState)
    assert state.chapter_num == 0
    assert 0 <= state.satisfaction_level <= 1

    monkeypatch.setattr(profile, "dimensions", {"curiosity": None})
    estimator._apply_dimension_interactions(profile)

    empty_state = estimator._generate_reader_state(None, 3)
    assert empty_state.chapter_num == 3
    estimator._apply_dimension_interactions(None)


def test_previous_profiles_non_mapping_do_not_break_tension():
    estimator = _Estimator()
    estimator._engagement_profiles = {"x": None}
    for method in (
        estimator._estimate_tension_perception,
        estimator._estimate_suspense_level,
    ):
        assert 0 <= method("紧张", ["紧张"]) <= 1


def test_split_segments_bad_max_and_non_string_rows():
    assert _split_into_segments("a\n\nb", max_segments=None)
    assert len(_split_into_segments("a\n\nb", max_segments=0)) >= 1


def test_simulator_public_entry_bad_content_and_chapter(tmp_path, monkeypatch):
    from core import reader_engagement_constants as constants
    from core.reader_engagement_simulator import ReaderEngagementSimulator

    monkeypatch.setattr(constants, "READER_ENGAGEMENT_DIR", tmp_path)
    simulator = ReaderEngagementSimulator()
    monkeypatch.setattr(simulator, "_save_all_state", lambda: None)
    monkeypatch.setattr(simulator, "_publish_event", lambda *args, **kwargs: None)
    for attr in (
        "_engagement_profiles", "_reader_states", "_engagement_curves",
        "_disengagement_risks", "_hook_qualities", "_cliffhanger_qualities",
        "_retention_scores", "_mystery_balance",
    ):
        monkeypatch.setattr(simulator, attr, {})
    monkeypatch.setattr(simulator, "_engagement_trend", [])
    for chapter in ("bad", -3, None):
        profile = simulator.simulate_chapter_engagement(None, chapter)
        assert 0 <= profile.overall_engagement <= 1
    assert 0 <= simulator.estimate_engagement_curve(None, 0).average_engagement <= 1
    assert simulator.detect_disengagement_points(None, 0).risk_score >= 0
    assert 0 <= simulator.calculate_opening_hook_quality(None, 0).hook_score <= 1
    assert 0 <= simulator.calculate_closing_hook_quality(None, 0).cliffhanger_score <= 1
