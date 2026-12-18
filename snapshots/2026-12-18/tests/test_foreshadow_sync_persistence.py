"""accepted 伏笔同步必须即时落盘；保存失败不得回执投影 current。"""
from __future__ import annotations

from core.chapter_state_store import ChapterStateStore
from tests.test_projection_rebuilders import _accepted


def _verified_snapshot(tmp_path):
    from core.projection_fact_rebuild import persist_verified_fact_snapshot

    persist_verified_fact_snapshot(
        tmp_path, 1,
        {"entities": [{"name": "林远"}], "hooks": [{
            "description": "三张工牌的来历成谜", "evidence": "三张工牌放在桌上",
        }]},
        verification={"mode": "llm", "semantic_status": "checked"},
    )


def test_verified_manager_seed_is_saved_even_inside_auto_save_window(tmp_path):
    import time

    from core.foreshadowing_payoff_manager import (
        ForeshadowingPayoffManager, get_foreshadowing_manager,
    )
    from core.projection_foreshadow_recovery import recover_foreshadow_from_facts_snapshot

    accepted_hash = _accepted(tmp_path)
    manager = get_foreshadowing_manager(str(tmp_path))
    assert manager.save() is True
    manager._last_save_time = time.time()
    _verified_snapshot(tmp_path)
    receipt = recover_foreshadow_from_facts_snapshot(tmp_path, 1)
    assert receipt["status"] == "current", receipt
    reopened = ForeshadowingPayoffManager(state_file=manager._state_file)
    seeds = [s for s in reopened.list_seeds() if s.chapter_planted == 1]
    assert len(seeds) == 1
    assert seeds[0].metadata["content_hash"] == accepted_hash


def test_manager_save_failure_does_not_mark_foreshadow_current(tmp_path, monkeypatch):
    from core.foreshadowing_payoff_manager import get_foreshadowing_manager
    from core.projection_foreshadow_recovery import recover_foreshadow_from_facts_snapshot

    _accepted(tmp_path)
    _verified_snapshot(tmp_path)
    manager = get_foreshadowing_manager(str(tmp_path))
    monkeypatch.setattr(manager, "save", lambda: False)
    receipt = recover_foreshadow_from_facts_snapshot(tmp_path, 1)
    assert receipt["status"] == "failed"
    assert receipt["reason"] == "foreshadow_manager_state_save_failed"
    state = ChapterStateStore(tmp_path).load(1)
    target = next(
        item for item in state.derived_invalidations
        if item["target"] == "foreshadow"
    )
    assert target["status"] == "failed"
