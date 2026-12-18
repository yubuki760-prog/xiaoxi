"""伏笔链拒绝幽灵成员，转链保持唯一归属，删除呼应后同步链计数。"""
from __future__ import annotations

import json

from core.foreshadowing_models import ForeshadowingSeed, PayoffEvent
from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


def _manager(tmp_path):
    manager = ForeshadowingPayoffManager(state_file=tmp_path / "foreshadow.json")
    manager._config["enable_event_bus"] = False
    return manager


def _seed(manager):
    return manager.plant_seed(ForeshadowingSeed(description="伏笔", chapter_planted=1))


def test_create_chain_ignores_missing_seed_and_move_removes_old_chain(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)
    first = manager.create_chain("一", seed_ids=[seed_id, "missing"])
    second = manager.create_chain("二")

    assert manager.get_chain(first).seed_ids == [seed_id]

    assert manager.add_seed_to_chain(second, seed_id)
    assert manager.get_chain(first).seed_ids == []
    assert manager.get_chain(second).seed_ids == [seed_id]
    assert manager.get_seed(seed_id).chain_id == second


def test_deleted_payoff_is_removed_from_chain_and_status_recomputed(tmp_path):
    manager = _manager(tmp_path)
    chain_id = manager.create_chain("链", total_expected_payoffs=2)
    payoff_id = manager.record_payoff(PayoffEvent(description="呼应", chapter_num=2))
    assert manager.add_payoff_to_chain(chain_id, payoff_id)
    assert manager.get_chain(chain_id).current_payoffs == 1

    assert manager.delete_payoff(payoff_id)
    chain = manager.get_chain(chain_id)
    assert chain.payoff_ids == []
    assert chain.current_payoffs == 0
    assert chain.status == "active"


def test_legacy_null_urgency_loads_and_sorts(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)
    state = json.loads(manager._state_file.read_text(encoding="utf-8"))
    for seed in state["seeds"]:
        if seed["seed_id"] == seed_id:
            seed["urgency"] = None
    manager._state_file.write_text(json.dumps(state), encoding="utf-8")

    reloaded = ForeshadowingPayoffManager(state_file=manager._state_file)
    loaded_seed = reloaded.get_seed(seed_id)
    assert loaded_seed is not None
    assert loaded_seed.urgency == "relaxed"
    assert len(reloaded.find_unresolved_seeds()) == 1
    grouped = reloaded.get_seeds_by_urgency()
    assert any(seed.seed_id == seed_id for seed in grouped["relaxed"])
