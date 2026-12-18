"""二次 accepted 修订的派生投影失效与 effect 幂等。"""
from __future__ import annotations

import pytest

from core.chapter_lifecycle import ChapterState
from core.chapter_state_store import ChapterStateStore
from tests.test_chapter_state_store import _candidate, _legacy, _running


@pytest.fixture
def store(tmp_path):
    return ChapterStateStore(tmp_path)


def _assert_second_revision_invalidations(accepted1, accepted2) -> None:
    targets = {item["target"]: item for item in accepted2.derived_invalidations}
    assert {"summary", "facts", "chapter_card", "vector_index", "foreshadow", "audit", "export"} <= set(targets)
    assert all(item["status"] == "pending" for item in targets.values())
    assert targets["summary"]["source_hash"] == accepted2.accepted_hash
    assert targets["summary"]["previous_source_hash"] == accepted1.accepted_hash
    assert accepted2.effects["evt-1:accepted"] == accepted1.effects["evt-1:accepted"]


def _commit_second_revision(
    store: ChapterStateStore, installed1: ChapterState,
) -> tuple[ChapterState, ChapterState]:
    running2 = store.start_run(
        1, expected_version=installed1.version, run_id="run-2", fencing_token="token-2",
        plan_revision=8, lease_seconds=60,
    )
    second = store.write_candidate(
        1, expected_version=running2.version, run_id="run-2", fencing_token="token-2",
        content="第二版局部精修",
    )
    accepted2 = store.commit_candidate(
        1, expected_version=second.version, run_id="run-2", fencing_token="token-2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
        effect_key="evt-2:revision", effect={"progress_add": 1}, event_id="evt-2",
    )
    return second, accepted2


def _prepare_first_revision(store: ChapterStateStore) -> tuple[ChapterState, ChapterState]:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    first = _candidate(store, running.version, "第一版 accepted")
    accepted1 = store.commit_candidate(
        1, expected_version=first.version, run_id="run-1", fencing_token="token-1",
        content_hash=first.candidate_hash, quality_status="passed",
        effect_key="evt-1:accepted", effect={"progress_add": 1}, event_id="evt-1",
    )
    return accepted1, store.install_projections(1, content_hash=accepted1.accepted_hash)


def _assert_projection_rebuilt(store: ChapterStateStore, accepted2: ChapterState) -> None:
    installed2 = store.install_projections(1, content_hash=accepted2.accepted_hash)
    current = store.mark_derived_projections_current(
        1, content_hash=accepted2.accepted_hash,
        targets=["summary", "facts", "chapter_card", "vector_index", "foreshadow"],
        audit_status="current", export_status="pending",
    )
    assert current.derived_projection_status == "partial"
    assert {item["target"]: item["status"] for item in current.derived_invalidations}["export"] == "pending"
    assert installed2.projection_hash == accepted2.accepted_hash


def test_second_accepted_revision_marks_derived_projections_stale_without_replaying_effects(store: ChapterStateStore) -> None:
    accepted1, installed1 = _prepare_first_revision(store)
    second, accepted2 = _commit_second_revision(store, installed1)
    assert accepted2.previous_accepted_hash == accepted1.accepted_hash
    assert accepted2.accepted_hash != accepted1.accepted_hash
    assert accepted2.projection_status == "pending"
    assert accepted2.derived_projection_status == "stale"
    assert accepted2.derived_revision == 2
    _assert_second_revision_invalidations(accepted1, accepted2)

    restored = ChapterStateStore(store.project_dir).load(1)
    assert restored.derived_projection_status == "stale"
    assert restored.derived_revision == 2

    _assert_projection_rebuilt(store, accepted2)

    replay = store.commit_candidate(
        1, expected_version=second.version, run_id="run-2", fencing_token="token-2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
        effect_key="evt-2:revision", effect={"progress_add": 1}, event_id="evt-2",
    )
    assert replay.idempotent_replay is True
    assert len(replay.processed_events) == 2
