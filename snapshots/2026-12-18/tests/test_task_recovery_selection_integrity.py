from __future__ import annotations

import math

import pytest

from core.ai_controller_event_governance_mixin import AIEventGovernanceMixin


class _EventHost(AIEventGovernanceMixin):
    def __init__(self):
        self.messages = []
        self.failures = []
        self.learning_engine = None

    def _log(self, message, level="INFO", *args, **kwargs):
        self.messages.append(message)


@pytest.mark.parametrize("score", [math.nan, math.inf, -math.inf])
def test_non_finite_quality_score_is_not_displayed_or_learned_as_failure(score):
    host = _EventHost()
    host.learning_engine = type(
        "Learning", (), {"learn_from_failure": lambda self, **kwargs: host.failures.append(kwargs)}
    )()

    host._on_quality_inspected_event(chapter_num=1, score=score, score_basis="evaluated")

    assert "未形成有效综合分" in host.messages[0]
    assert "nan" not in host.messages[0].lower()
    assert "inf" not in host.messages[0].lower()
    assert host.failures == []


def test_huge_integer_score_does_not_crash_event_handler():
    host = _EventHost()

    host._on_quality_inspected_event(chapter_num=1, score=10**1000)

    assert "未形成有效综合分" in host.messages[0]


@pytest.mark.parametrize("coverage", [math.nan, math.inf, -math.inf])
def test_non_finite_coverage_is_not_rendered_as_percentage(coverage):
    host = _EventHost()

    host._on_quality_inspected_event(
        chapter_num=1, score=80, score_basis="partial", coverage=coverage,
    )

    assert "得分: 80" in host.messages[0]
    assert "nan%" not in host.messages[0]
    assert "inf%" not in host.messages[0]


def test_finite_low_score_still_triggers_failure_learning():
    host = _EventHost()
    host.learning_engine = type(
        "Learning", (), {"learn_from_failure": lambda self, **kwargs: host.failures.append(kwargs)}
    )()

    host._on_quality_inspected_event(chapter_num=2, score=65, score_basis="evaluated")

    assert "得分: 65" in host.messages[0]
    assert len(host.failures) == 1
