"""需求账本局部损坏不得让所有 ingress/demand 查询与写入崩溃。"""
from __future__ import annotations

import json

from core.demand_action_store import DemandActionStore


def test_non_mapping_containers_are_reinitialized(tmp_path):
    store = DemandActionStore(tmp_path)
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(json.dumps({
        "ingress": [], "demands": "bad", "parse_warnings": None,
    }), encoding="utf-8")

    ledger = store.load()

    assert ledger["ingress"] == {}
    assert ledger["demands"] == {}
    assert ledger["parse_warnings"] == {}
    assert store.get_demand("missing") is None
    assert store.get_ingress("missing") is None


def test_non_dict_demand_is_skipped_by_effect_search(tmp_path):
    store = DemandActionStore(tmp_path)
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(json.dumps({
        "demands": {"bad": None, "valid": {"actions": [
            {"action_id": "a1", "effect_key": "effect-1"},
            "bad-action",
        ]}},
        "ingress": {},
    }), encoding="utf-8")

    action = store.find_by_effect_key("effect-1")
    assert action is not None
    assert action["action_id"] == "a1"
    assert store.find_by_effect_key("missing") is None


def test_start_attempt_bad_count_does_not_crash(tmp_path):
    store = DemandActionStore(tmp_path)
    demand_id = "d1"
    store.ensure_demand(demand_id=demand_id, request_hash="h", actions=[{"type": "x"}])
    demand = store.load()
    demand["demands"][demand_id]["actions"][0]["attempt"] = "bad"
    store._write(demand)

    action = store.start_attempt(demand_id, f"{demand_id}:action:0")

    assert action["attempt"] == 1
    assert action["status"] == "running"
