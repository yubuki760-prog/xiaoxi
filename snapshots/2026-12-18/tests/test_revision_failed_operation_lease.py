"""修订操作在提交前失败时，不得把章节锁在十分钟租约里。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.chapter_state_store import ChapterStateStore
from core.prose_revision_core import RevisionConflictError
from core.prose_revision_service import RevisionService


def _accepted_chapter(tmp_path: Path, text: str = "林远站在门口。"):
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="setup",
        fencing_token="setup-token", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="setup",
        fencing_token="setup-token", content=text,
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="setup",
        fencing_token="setup-token", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    return store, accepted


def test_failed_revert_releases_new_lease(tmp_path):
    store, accepted = _accepted_chapter(tmp_path)
    service = RevisionService(tmp_path, chapter_num=1)

    with pytest.raises(RevisionConflictError, match="no_previous_accepted_revision"):
        service.revert()

    state = store.load(1)
    assert not store._lease_active(state)
    assert state.lease_owner == ""
    assert state.source_status == "accepted_user"
    assert state.quality_status == "passed"
    # 失败操作不能推进正文或伪造 accepted 版本内容。
    assert state.accepted_hash == accepted.accepted_hash


def test_unsafe_adopt_after_prepare_keeps_candidate_without_lease(tmp_path):
    store, accepted = _accepted_chapter(tmp_path)
    service = RevisionService(tmp_path, chapter_num=1)
    text = "林远站在门口。"
    report = service.prepare(
        plan={"replacements": [{
            "start": 0, "end": len(text), "replacement": "林远停在门口。",
        }]},
        protected_facts=[], idempotency_key="unsafe-prepared",
    )
    report["safe"] = False

    with pytest.raises(ValueError, match="blocked_revision_requires_new_diff"):
        service.adopt(report)

    state = store.load(1)
    assert not store._lease_active(state)
    assert state.source_status == "candidate"
    assert state.quality_status == "needs_review"
    assert state.candidate_hash == report["candidate_hash"]
    assert state.accepted_hash == accepted.accepted_hash


def test_prepare_failure_restores_previous_accepted_state(tmp_path, monkeypatch):
    store, accepted = _accepted_chapter(tmp_path)
    service = RevisionService(tmp_path, chapter_num=1)

    def fail(*_args, **_kwargs):
        raise OSError("simulated report write failure")

    monkeypatch.setattr("core.prose_revision_service.create_revision_candidate", fail)
    with pytest.raises(OSError, match="simulated"):
        service.prepare(
            plan={}, protected_facts=[], idempotency_key="prepare-fail",
        )

    state = store.load(1)
    assert state.lease_owner == ""
    assert state.source_status == "accepted_user"
    assert state.quality_status == "passed"
    assert state.accepted_hash == accepted.accepted_hash


def test_successful_prepare_keeps_candidate_but_releases_lease(tmp_path):
    store, accepted = _accepted_chapter(tmp_path)
    service = RevisionService(tmp_path, chapter_num=1)
    text = "林远站在门口。"

    report = service.prepare(
        plan={"replacements": [{
            "start": 0, "end": len(text), "replacement": "林远停在门口。",
        }]},
        protected_facts=[], idempotency_key="prepare-ok",
    )

    state = store.load(1)
    assert report["candidate_hash"] != accepted.accepted_hash
    assert state.lease_owner == ""
    assert state.source_status == "candidate"
    assert state.candidate_hash == report["candidate_hash"]
    assert state.accepted_hash == accepted.accepted_hash


def test_prepare_idempotent_replay_restores_candidate_hash(tmp_path):
    store, accepted = _accepted_chapter(tmp_path)
    service = RevisionService(tmp_path, chapter_num=1)
    text = "林远站在门口。"
    kwargs = {
        "plan": {"replacements": [{
            "start": 0, "end": len(text), "replacement": "林远停在门口。",
        }]},
        "protected_facts": [], "idempotency_key": "prepare-replay",
    }
    first = service.prepare(**kwargs)

    second = service.prepare(**kwargs)

    state = store.load(1)
    assert second["idempotent_replay"] is True
    assert second["candidate_hash"] == first["candidate_hash"]
    assert state.candidate_hash == first["candidate_hash"]
    assert state.source_status == "candidate"
    assert state.lease_owner == ""
    assert state.accepted_hash == accepted.accepted_hash


def test_adopt_failure_does_not_release_a_reused_active_run(tmp_path):
    store, accepted = _accepted_chapter(tmp_path)
    running = store.start_run(
        1, expected_version=store.load(1).version, run_id="writer-run",
        fencing_token="writer-token", lease_seconds=600,
    )
    service = RevisionService(tmp_path, chapter_num=1)
    report = {
        "idempotency_key": "unsafe-active",
        "candidate_hash": "c" * 64,
        "safe": False,
        "run_id": "writer-run",
    }

    with pytest.raises(ValueError, match="blocked_revision_requires_new_diff"):
        service.adopt(report)

    state = store.load(1)
    assert state.run_id == "writer-run"
    assert state.fencing_token == "writer-token"
    assert store._lease_active(state)
    assert state.accepted_hash == accepted.accepted_hash
    assert running.run_id == "writer-run"
