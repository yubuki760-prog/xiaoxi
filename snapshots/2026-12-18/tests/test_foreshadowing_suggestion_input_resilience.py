"""P358: 伏笔建议对坏情节点/坏种子/坏阶段安全，且不改变有效匹配语义。"""
from __future__ import annotations

import threading
from typing import Any

from core.foreshadowing_models import ForeshadowingSeed, PayoffStatus
from core.foreshadowing_suggestion_mixin import ForeshadowingSuggestionMixin


class _Manager(ForeshadowingSuggestionMixin):
    def __init__(self, seeds):
        self._lock = threading.RLock()
        self._seeds = {seed.seed_id: seed for seed in seeds}
        self._payoffs = {}

    def _seed_source_unverified(self, seed):
        return False

    def get_links_for_seed(self, seed_id):
        return []

    def get_payoff_satisfaction_estimate(self, seed_id):
        return 0.8


def _seed(**overrides: Any) -> ForeshadowingSeed:
    values: dict[str, Any] = {
        "seed_id": "s1",
        "description": "一封旧信藏着身世",
        "keywords": ["旧信"],
        "tags": ["信件"],
        "chapter_planted": 1,
        "reinforce_count": 1,
        "importance_score": 0.6,
        "status": PayoffStatus.PLANTED.value,
    }
    values.update(overrides)
    return ForeshadowingSeed(**values)


def test_detect_missing_skips_non_mapping_and_normalizes_bad_fields():
    manager = _Manager([_seed()])
    result = manager.detect_missing_foreshadowing([
        None,
        7,
        "bad",
        {"description": None, "chapter_num": "bad", "keywords": None},
        {"description": "旧信", "chapter_num": 5, "keywords": [None, 7, "旧信"]},
    ])
    assert len(result) == 2
    assert result[0]["plot_description"] == ""
    assert result[0]["chapter_num"] == 0
    assert result[1]["chapter_num"] == 5
    assert result[1]["matching_seeds_count"] == 1


def test_detect_missing_bad_root_returns_empty():
    manager = _Manager([])
    assert manager.detect_missing_foreshadowing(None) == []
    assert manager.detect_missing_foreshadowing({}) == []


def test_matching_seed_bad_text_fields_do_not_crash_or_match_everything():
    seed = _seed(description=None, keywords=None, tags=[None, "旧信"])  # type: ignore[arg-type]
    manager = _Manager([seed])
    matches = manager._matching_seeds_for_plot(5, ["旧信"])
    assert len(matches) == 1
    assert matches[0]["description"] == ""
    assert manager._matching_seeds_for_plot(5, [None, 3]) == []


def test_upcoming_payoffs_bad_numeric_fields_do_not_crash():
    seed = _seed(chapter_planted=None, expected_payoff_chapter="bad", reinforce_count=None,
                 importance_score="bad")
    manager = _Manager([seed])
    result = manager.suggest_upcoming_payoffs(5)
    assert len(result) == 1
    assert result[0]["reinforce_count"] == 0
    assert result[0]["importance_score"] == 0.5


def test_upcoming_bad_chapter_and_window_return_empty_or_bounded():
    manager = _Manager([_seed()])
    assert manager.suggest_upcoming_payoffs("bad") == []
    assert manager.suggest_upcoming_payoffs(1, window=-1)[0]["seed_id"] == "s1"
    assert manager.suggest_upcoming_payoffs(0) == []
    bad_window = manager.suggest_upcoming_payoffs(5, window="bad")
    assert len(bad_window) == 1
    assert bad_window[0]["seed_id"] == "s1"


def test_seed_not_mapping_is_skipped():
    manager = _Manager([])
    manager._seeds["bad"] = None
    assert manager.suggest_upcoming_payoffs(5) == []
    assert manager.suggest_seeds_for_phase("opening")[0]["current_unresolved"] == 0


def test_suggest_phase_bad_value_and_unresolved_bad_status(monkeypatch):
    seed = _seed()
    manager = _Manager([seed])
    assert manager.suggest_seeds_for_phase(None) == []
    assert manager.suggest_seeds_for_phase("OPENING")[0]["phase"] == "OPENING"
    monkeypatch.setattr(seed, "status", None)
    assert manager.suggest_seeds_for_phase("opening")[0]["current_unresolved"] == 0


def test_non_mapping_source_metadata_is_not_crashing(monkeypatch):
    from core.foreshadowing_content_planter import source_unverified

    seed = _seed()
    monkeypatch.setattr(seed, "metadata", ["bad"])
    assert source_unverified(seed) is False


def test_strategy_bad_numeric_and_unknown_seed():
    seed = _seed(reinforce_count=None, importance_score=None)
    manager = _Manager([seed])
    result = manager.suggest_payoff_strategy("s1")
    assert result["reinforce_count"] == 0
    assert result["importance_score"] == 0.5
    assert result["recommended_strategies"]
    assert manager.suggest_payoff_strategy("missing") == {"error": "seed_not_found"}


def test_plot_type_hints_bad_description_returns_defaults():
    manager = _Manager([])
    assert manager._suggest_foreshadow_types_for_plot(None, []) == ["subtle_hint", "direct_hint"]
