"""中断重写后恢复上一 accepted 版本的状态、分数与处置证据。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.chapter_state_store import ChapterStateStore
from tests.test_chapter_state_store import _candidate, _legacy, _running


@pytest.fixture
def store(tmp_path: Path) -> ChapterStateStore:
    return ChapterStateStore(tmp_path)


def test_interrupted_rewrite_recovers_previous_accepted_quality_not_generating(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "已接受稿")
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1", fencing_token="token-1",
        content_hash=candidate.candidate_hash, quality_status="tolerated", score=66,
        disposition="tolerated", issue_codes=["coverage_partial"],
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    rewritten = store.start_run(
        1, expected_version=accepted.version + 1, run_id="run-2", fencing_token="token-2",
        lease_seconds=60,
    )
    assert rewritten.quality_status == "generating"
    assert rewritten.source_status == "candidate"

    recovered = store.recover_chapter(1)

    assert recovered["action"] in {"repaired", "current"}
    state = store.load(1)
    assert state.source_status == "accepted_ai"
    assert state.accepted_hash == accepted.accepted_hash
    assert state.quality_status == "tolerated"
    assert state.score == 66


def test_already_restored_accepted_source_with_generating_quality_is_still_repaired(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "真实run013已接受稿")
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1", fencing_token="token-1",
        content_hash=candidate.candidate_hash, quality_status="tolerated", score=66,
        disposition="tolerated",
    )
    current = store.install_projections(1, content_hash=accepted.accepted_hash)
    current.quality_status = "generating"
    current.history.append({
        "axis": "run", "reason": "lease_acquired", "run_id": "run-late",
        "previous_accepted_quality": {
            "accepted_hash": accepted.accepted_hash, "quality_status": "tolerated",
            "score": 66, "disposition": "tolerated", "issue_codes": [],
        },
    })
    store._save_next_version(current)

    result = store.recover_chapter(1)

    state = store.load(1)
    assert result["action"] == "quality_repaired"
    assert state.source_status == "accepted_ai"
    assert state.quality_status == "tolerated"
    assert state.score == 66
    assert state.history[-1]["reason"] == "restore_previous_accepted_quality"


def test_legacy_history_without_snapshot_recovers_quality_from_same_hash_event(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    candidate = _candidate(store, running.version, "历史已接受稿")
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1", fencing_token="token-1",
        content_hash=candidate.candidate_hash, quality_status="passed", score=91,
    )
    running2 = store.start_run(
        1, expected_version=accepted.version, run_id="run-2", fencing_token="token-2",
    )
    for event in running2.history:
        if event.get("reason") == "run_started":
            event.pop("previous_accepted_quality", None)
    store._save_next_version(running2)

    store.recover_chapter(1)

    state = store.load(1)
    assert state.quality_status == "passed"
    assert state.score == 91
