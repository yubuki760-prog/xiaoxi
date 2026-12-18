"""P337: foreshadowing analysis must tolerate bad chapter/range/config values."""

from __future__ import annotations

import pytest

from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


@pytest.fixture
def manager():
    return ForeshadowingPayoffManager()


@pytest.mark.parametrize("chapter", [None, "bad", float("nan")])
def test_overdue_bad_chapter_returns_empty(manager, chapter):
    assert manager.detect_overdue_seeds(chapter) == []


@pytest.mark.parametrize("chapter", [None, "bad", float("nan")])
def test_profile_bad_chapter_returns_empty_profile(manager, chapter):
    profile = manager.get_chapter_foreshadowing_profile(chapter)

    assert profile["planted"] == []
    assert profile["unresolved_count"] == 0


def test_payoff_density_bad_range_returns_empty_distribution(manager):
    result = manager.calculate_payoff_density(("a", 1))

    assert result["total_payoffs"] == 0
    assert result["densities"] == {}


def test_overload_bad_density_config_uses_safe_default(manager):
    manager._seeds_by_chapter = {1: set()}
    manager._config["max_seeds_per_chapter"] = "bad"

    result = manager.detect_seed_overload()

    assert isinstance(result["total_seeds"], int)
    assert isinstance(result["overload_score"], float)


def test_overdue_negative_threshold_is_normalized(manager):
    assert manager.detect_overdue_seeds(1, max_chapters=None) == []


def test_fully_paid_seed_is_never_reported_overdue(manager):
    from core.foreshadowing_models import ForeshadowingSeed, PayoffStatus

    seed = ForeshadowingSeed(
        seed_id="paid", chapter_planted=1,
        status=PayoffStatus.FULLY_PAID.value,
    )
    manager._seeds = {seed.seed_id: seed}

    assert manager.detect_overdue_seeds(100) == []
