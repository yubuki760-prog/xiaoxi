"""ChapterStateStore 恢复与派生失效语义：中断改写恢复 accepted 质量、
无快照旧历史按同 hash 事件恢复、二次 accepted 使派生投影失效且不重放 effects。
（自 test_chapter_state_store.py 拆分：恢复类职责独立成文件，控制单文件体积。）"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.chapter_state_store import ChapterStateStore


@pytest.fixture
def store(tmp_path: Path) -> ChapterStateStore:
    return ChapterStateStore(tmp_path)


def _legacy(store: ChapterStateStore, number: int = 1, text: str = "旧正文"):
    return store.initialize_legacy(number, text)


def _running(store: ChapterStateStore, expected: int, token: str = "token-1"):
    return store.start_run(
        1, expected_version=expected, run_id="run-1", fencing_token=token,
        plan_revision=7, lease_seconds=60,
    )


def _candidate(store: ChapterStateStore, expected: int, text: str = "最佳候选稿"):
    return store.write_candidate(
        1, expected_version=expected, run_id="run-1",
        fencing_token="token-1", content=text,
    )


def test_second_accepted_revision_marks_derived_projections_stale_without_replaying_effects(store: ChapterStateStore) -> None:
    legacy = _legacy(store, text="旧稿")
    running = _running(store, legacy.version)
    first = _candidate(store, running.version, "第一版 accepted")
    accepted1 = store.commit_candidate(
        1, expected_version=first.version, run_id="run-1", fencing_token="token-1",
        content_hash=first.candidate_hash, quality_status="passed",
        effect_key="evt-1:accepted", effect={"progress_add": 1}, event_id="evt-1",
    )
    installed1 = store.install_projections(1, content_hash=accepted1.accepted_hash)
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
    assert accepted2.previous_accepted_hash == accepted1.accepted_hash
    assert accepted2.accepted_hash != accepted1.accepted_hash
    assert accepted2.projection_status == "pending"
    assert accepted2.derived_projection_status == "stale"
    assert accepted2.derived_revision == 2
    targets = {item["target"]: item for item in accepted2.derived_invalidations}
    assert {"summary", "facts", "chapter_card", "vector_index", "foreshadow", "audit", "export"} <= set(targets)
    assert all(item["status"] == "pending" for item in targets.values())
    assert targets["summary"]["source_hash"] == accepted2.accepted_hash
    assert targets["summary"]["previous_source_hash"] == accepted1.accepted_hash
    assert accepted2.effects["evt-1:accepted"] == accepted1.effects["evt-1:accepted"]

    restored = ChapterStateStore(store.project_dir).load(1)
    assert restored.derived_projection_status == "stale"
    assert restored.derived_revision == 2

    installed2 = store.install_projections(1, content_hash=accepted2.accepted_hash)
    current = store.mark_derived_projections_current(
        1, content_hash=accepted2.accepted_hash,
        targets=["summary", "facts", "chapter_card", "vector_index", "foreshadow"],
        audit_status="current", export_status="pending",
    )
    assert current.derived_projection_status == "partial"
    assert {item["target"]: item["status"] for item in current.derived_invalidations}["export"] == "pending"
    assert installed2.projection_hash == accepted2.accepted_hash

    replay = store.commit_candidate(
        1, expected_version=second.version, run_id="run-2", fencing_token="token-2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
        effect_key="evt-2:revision", effect={"progress_add": 1}, event_id="evt-2",
    )
    assert replay.idempotent_replay is True
    assert len(replay.processed_events) == 2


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
    assert state.disposition == "tolerated"
    assert state.issue_codes == ["coverage_partial"]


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
