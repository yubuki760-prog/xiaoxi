"""P385: degradation tracking must survive malformed telemetry and callers.

CDT is called from LLM cascade, fallback and state recovery paths.  A non-string
capability, unknown level/category, ``None`` feature list or bad query limit
must not break the fallback decision path.  Valid events, recovery semantics
and alerting keep their existing behavior.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.capability_degradation import (
    CapabilityDegradationTracker,
    DegradationCategory,
    DegradationLevel,
    track_degradation,
)


@pytest.fixture
def tracker() -> Any:
    CapabilityDegradationTracker.reset_instance()
    instance = CapabilityDegradationTracker()
    instance.reset()
    yield instance
    CapabilityDegradationTracker.reset_instance()


def test_quality_loss_non_finite_and_boundaries() -> None:
    assert DegradationLevel.from_quality_loss(-10) is DegradationLevel.FULL
    assert DegradationLevel.from_quality_loss(float("nan")) is DegradationLevel.FAILED
    assert DegradationLevel.from_quality_loss(cast(Any, None)) is DegradationLevel.FAILED
    assert DegradationLevel.from_quality_loss(cast(Any, "10")) is DegradationLevel.GRACEFUL


def test_register_normalizes_bad_names_levels_and_collections(tracker: Any) -> None:
    event = tracker.register_degradation(
        capability="  llm  ",
        level="bogus-level",
        category="bogus-category",
        reason=None,
        quality_impact=7,
        affected_features=["a", None, 3],
        context=None,
    )
    assert event.capability == "llm"
    assert event.level is DegradationLevel.FALLBACK
    assert event.category is DegradationCategory.LLM_CALL
    assert event.reason == ""
    assert event.quality_impact == "7"
    assert event.affected_features == ["a", "3"]
    assert event.context == {}
    assert tracker.is_degraded("llm") is True


@pytest.mark.parametrize("name", [None, "", "   ", 7])
def test_register_rejects_invalid_capability_name(tracker: Any, name: Any) -> None:
    with pytest.raises(ValueError, match="能力名称"):
        tracker.register_degradation(name, DegradationLevel.MINIMAL)
    assert tracker.get_total_capabilities() == 0


def test_getters_and_recovery_tolerate_bad_names(tracker: Any) -> None:
    assert tracker.get_level(None) is DegradationLevel.FULL
    assert tracker.is_tracking(7) is False
    assert tracker.is_degraded(None, min_level="bogus") is False
    assert tracker.is_healthy(None) is True
    assert tracker.get_status(None) is None
    assert tracker.register_recovery(None) is None
    assert tracker.register_recovery("missing") is None


def test_query_limits_and_subscriptions_validate(tracker: Any) -> None:
    tracker.register_degradation("cap", DegradationLevel.MINIMAL)
    assert tracker.get_alerts(limit=None) == []
    assert len(tracker.get_recent_events(limit=None)) == 1
    assert len(tracker.get_recent_events(limit="bad")) == 1
    assert len(tracker.get_recent_events(limit=-1)) == 1
    assert len(tracker.get_recent_events(limit=0)) == 1
    assert tracker.get_recent_events(capability=7) == []
    _assert_subscription_validation(tracker)


def _assert_subscription_validation(tracker: Any) -> None:
    assert tracker.subscribe(None, lambda event: None) is False
    assert tracker.subscribe("a", None) is False  # type: ignore[arg-type]
    assert tracker.unsubscribe(None) is False
    assert tracker.subscribe_alerts("a", lambda alert: None) is True
    assert tracker.unsubscribe_alerts("a") is True


def test_execute_tracking_non_callable_and_bad_level(tracker: Any) -> None:
    result, degraded, event = tracker.execute_with_degradation_tracking(
        "cap", None, fallback_level="bad", fallback_result="fallback"
    )
    assert result == "fallback"
    assert degraded is True
    assert event is not None
    assert event.level is DegradationLevel.FALLBACK


def test_module_track_degradation_rejects_bad_name() -> None:
    CapabilityDegradationTracker.reset_instance()
    with pytest.raises(ValueError, match="能力名称"):
        track_degradation(cast(Any, None), DegradationLevel.FULL)
    CapabilityDegradationTracker.reset_instance()
