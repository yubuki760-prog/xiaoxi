"""P366: 伏笔模型与持久化状态对坏类型/坏集合保持可用。"""
from __future__ import annotations

import json
from typing import Any, cast

import pytest

from core.foreshadowing_models import (
    ForeshadowingChain,
    ForeshadowingSeed,
    PayoffEvent,
    PayoffLink,
)
from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


@pytest.mark.parametrize("model", [ForeshadowingSeed, PayoffEvent, PayoffLink, ForeshadowingChain])
def test_from_dict_bad_scalar_and_collection_types(model):
    record = model.from_dict({
        "seed_id": None, "payoff_id": None, "link_id": None, "chain_id": None,
        "chapter_planted": "bad", "chapter_num": None, "word_count": [],
        "tags": None, "keywords": 7, "linked_seed_ids": "s1", "seed_ids": None,
        "payoff_ids": {}, "metadata": [], "importance_score": None,
        "complexity_score": "bad", "intensity": float("nan"),
        "total_expected_payoffs": "bad", "current_payoffs": None,
        "description": None, "status": None,
    })
    assert record.to_dict()
    if hasattr(record, "tags"):
        assert record.tags == []
    if hasattr(record, "metadata"):
        assert record.metadata == {}


def test_direct_constructor_none_lists_safe_for_indices():
    seed = ForeshadowingSeed(seed_id="s1", tags=cast(Any, None), keywords=cast(Any, None), linked_payoff_ids=cast(Any, None))
    payoff = PayoffEvent(payoff_id="p1", linked_seed_ids=cast(Any, None), tags=cast(Any, None))
    assert seed.tags == []
    assert payoff.linked_seed_ids == []


def test_manager_loads_good_records_despite_bad_collections_and_config(tmp_path):
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps({
        "config": [],
        "seeds": [
            {"seed_id": "good", "chapter_planted": 1, "tags": ["伏笔"]},
            None,
            {"seed_id": "bad", "chapter_planted": "bad", "tags": None},
        ],
        "payoffs": {"not": "a list"},
        "links": None,
        "chains": [{"chain_id": "c1", "seed_ids": None}],
        "statistics": [],
    }), encoding="utf-8")
    manager = ForeshadowingPayoffManager(state_file)
    assert set(manager._seeds) == {"good", "bad"}
    assert "c1" in manager._chains
    assert manager._seeds_by_chapter[1] == {"good"}
    assert manager._seeds_by_chapter[0] == {"bad"}
    assert isinstance(manager._statistics, dict)
    assert manager.get_config()["enable_auto_save"] is True


def test_manager_root_non_object_does_not_crash(tmp_path):
    state_file = tmp_path / "state.json"
    state_file.write_text("[]", encoding="utf-8")
    manager = ForeshadowingPayoffManager(state_file)
    assert manager._seeds == {}


def test_rebuild_indices_with_non_string_tags_and_ids(tmp_path):
    manager = ForeshadowingPayoffManager(tmp_path / "state.json")
    seed = ForeshadowingSeed(seed_id="s1", tags=cast(Any, [None, 7, "好"]), chapter_planted=2)
    payoff = PayoffEvent(payoff_id="p1", chapter_num=3, linked_seed_ids=cast(Any, [None, "s1"]))
    manager._seeds = {"s1": seed}
    manager._payoffs = {"p1": payoff}
    manager._links = {}
    manager._rebuild_indices()
    assert manager._seeds_by_tag["好"] == {"s1"}
    assert manager._pending_links["s1"] == ["p1"]
