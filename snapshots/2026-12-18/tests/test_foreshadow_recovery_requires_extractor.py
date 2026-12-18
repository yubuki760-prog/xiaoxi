"""foreshadow 补偿：无抽取器/无证据不得标 current，真实结果按 hash 幂等。"""
from __future__ import annotations

import json

from core.chapter_state_store import ChapterStateStore
from core.projection_rebuilders import recover_pending_foreshadow
from tests.test_projection_rebuilders import _accepted


def test_missing_extractor_keeps_pending(tmp_path):
    _accepted(tmp_path)
    receipt = recover_pending_foreshadow(tmp_path, 1)
    assert receipt["status"] == "pending"
    assert receipt["reason"] == "real_foreshadow_extractor_required"
    target = next(
        item for item in ChapterStateStore(tmp_path).load(1).derived_invalidations
        if item["target"] == "foreshadow"
    )
    assert target["status"] == "pending"


def test_verified_hooks_write_hash_and_are_idempotent(tmp_path):
    accepted_hash = _accepted(tmp_path)
    evidence = "三张工牌放在桌上"

    def extractor(_content, _chapter):
        return {"hooks": [{"description": "三张工牌的来历成谜", "evidence": evidence}]}

    first = recover_pending_foreshadow(tmp_path, 1, extractor=extractor)
    assert first["status"] == "current", first
    tracker = json.loads((tmp_path / "system" / "foreshadow_tracker.json").read_text(encoding="utf-8"))
    assert len(tracker["foreshadows"]) == 1
    assert tracker["foreshadows"][0]["source_hash"] == accepted_hash

    second = recover_pending_foreshadow(tmp_path, 1, extractor=extractor)
    assert second["status"] == "current"
    tracker = json.loads((tmp_path / "system" / "foreshadow_tracker.json").read_text(encoding="utf-8"))
    assert len(tracker["foreshadows"]) == 1


def test_verified_fact_snapshot_syncs_manager_without_llm_and_is_idempotent(tmp_path):
    from core.foreshadowing_payoff_manager import get_foreshadowing_manager
    from core.projection_fact_rebuild import persist_verified_fact_snapshot
    from core.projection_foreshadow_recovery import recover_foreshadow_from_facts_snapshot

    accepted_hash = _accepted(tmp_path)
    persist_verified_fact_snapshot(
        tmp_path, 1,
        {"entities": [{"name": "林远"}], "hooks": [{
            "name": "工牌来历", "description": "三张工牌的来历成谜",
            "evidence": "三张工牌放在桌上",
        }]},
        verification={"mode": "llm", "semantic_status": "checked"},
    )
    first = recover_foreshadow_from_facts_snapshot(tmp_path, 1)
    assert first["status"] == "current", first
    manager = get_foreshadowing_manager(str(tmp_path))
    seeds = [s for s in manager.list_seeds() if s.chapter_planted == 1]
    assert len(seeds) == 1
    assert seeds[0].metadata["content_hash"] == accepted_hash
    second = recover_foreshadow_from_facts_snapshot(tmp_path, 1)
    assert second["status"] == "current"
    assert len([s for s in manager.list_seeds() if s.chapter_planted == 1]) == 1


def test_verified_projection_supersedes_same_hash_heuristic_seed(tmp_path):
    from core.foreshadowing_models import ForeshadowingSeed
    from core.foreshadowing_payoff_manager import get_foreshadowing_manager
    from core.projection_fact_rebuild import persist_verified_fact_snapshot
    from core.projection_foreshadow_recovery import recover_foreshadow_from_facts_snapshot

    accepted_hash = _accepted(tmp_path)
    manager = get_foreshadowing_manager(str(tmp_path))
    heuristic = ForeshadowingSeed(
        description="她似乎听见门外有人低语", chapter_planted=1,
        metadata={
            "source": "auto_plant_from_content", "content_hash": accepted_hash,
            "event_id": "old-accepted-event",
        },
    )
    manager.plant_seed(heuristic)
    persist_verified_fact_snapshot(
        tmp_path, 1,
        {"entities": [{"name": "林远"}], "hooks": [{
            "description": "三张工牌的来历成谜", "evidence": "三张工牌放在桌上",
        }]},
        verification={"mode": "llm", "semantic_status": "checked"},
    )
    assert recover_foreshadow_from_facts_snapshot(tmp_path, 1)["status"] == "current"
    stale = manager.get_seed(heuristic.seed_id)
    assert stale.status == "stale_unverified"
    assert stale.metadata["excluded_from_prompts"] is True
    assert all(
        item.seed_id != heuristic.seed_id for item in manager.find_unresolved_seeds()
    )
    assert all(
        item.get("seed_id") != heuristic.seed_id
        for item in manager.suggest_upcoming_payoffs(2)
    )


def test_all_rejected_hooks_do_not_become_zero_seed_current(tmp_path):
    from core.projection_fact_rebuild import persist_verified_fact_snapshot
    from core.projection_foreshadow_recovery import recover_foreshadow_from_facts_snapshot

    _accepted(tmp_path)
    persist_verified_fact_snapshot(
        tmp_path, 1, {"entities": [{"name": "林远"}], "hooks": []},
        rejected=[{"kind": "hook", "claim": {"content": "不存在的幕后"}}],
        verification={"mode": "llm", "semantic_status": "checked"},
    )
    receipt = recover_foreshadow_from_facts_snapshot(tmp_path, 1)
    assert receipt["status"] == "pending"
    assert receipt["reason"] == "all_hook_claims_rejected"


def test_unverified_hook_evidence_keeps_pending(tmp_path):
    _accepted(tmp_path)

    def extractor(_content, _chapter):
        return {"hooks": [{"description": "正文不存在的幕后真相", "evidence": "完全不存在的引文"}]}

    receipt = recover_pending_foreshadow(tmp_path, 1, extractor=extractor)
    assert receipt["status"] == "pending"
    assert receipt["reason"] == "no_verified_new_seed"
