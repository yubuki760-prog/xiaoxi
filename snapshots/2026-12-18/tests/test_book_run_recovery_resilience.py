"""BookRun 崩溃恢复中失败记录与依赖决策的回归。"""
from __future__ import annotations

from core.book_run import BookRunRunner
from tests.test_book_run import FakeAdapter, make_store, start


def test_failed_hard_block_record_is_not_skipped_during_recovery(tmp_path):
    store = make_store(tmp_path)
    run = start(store, run_id="run-recovery", end_chapter=2, total_chapters=2)

    def seed(current):
        current["status"] = "running"
        current["current_chapter"] = 1
        current["chapters"]["1"] = {
            "chapter": 1, "state": "failed", "accepted": False,
            "usable_as_context": False, "error_type": "provider_unavailable",
            "failure_history": [{"error_type": "provider_unavailable"}],
        }
        current["finalization"]["status"] = "pending"
        current["finalization"]["replay_required"] = True

    store.update(run["run_id"], expected_version=run["version"], mutator=seed)
    adapter = FakeAdapter()

    result = BookRunRunner(store, adapter, owner="recovery", lease_seconds=0).run(run["run_id"])

    assert adapter.calls == []
    assert result["status"] == "failed"
    assert result["stop_reason"] == "provider_unavailable"
    latest = store.get(run["run_id"])
    assert latest["current_chapter"] == 1
    assert latest["chapters"]["1"]["state"] == "failed"


def test_failed_record_with_independent_decision_can_resume(tmp_path):
    store = make_store(tmp_path)
    run = start(store, run_id="run-independent", end_chapter=2, total_chapters=2)

    def seed(current):
        current["current_chapter"] = 1
        current["chapters"]["1"] = {
            "chapter": 1, "state": "failed", "dependency_decision": "independent",
            "accepted": False, "error_type": "dependency_blocked",
            "failure_history": [{"error_type": "dependency_blocked"}],
        }

    store.update(run["run_id"], expected_version=run["version"], mutator=seed)
    adapter = FakeAdapter()

    result = BookRunRunner(store, adapter, owner="recovery", lease_seconds=0).run(run["run_id"])

    assert adapter.calls == [2]
    assert result["status"] == "failed"
    assert store.get(run["run_id"])["current_chapter"] == 3
