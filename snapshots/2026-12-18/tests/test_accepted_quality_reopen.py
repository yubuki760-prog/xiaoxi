"""已接受章节被真实复评确认硬违规时，必须能按 hash 重开而非永久放行。"""
from __future__ import annotations

import pytest

from core.chapter_quality_receipt import QualityHashConflictError
from core.chapter_state_store import ChapterStateStore
from tests.test_projection_rebuilders import _accepted


def test_confirmed_hard_violation_reopens_accepted_without_deleting_body(tmp_path):
    accepted_hash = _accepted(tmp_path)
    body = (tmp_path / "02_章节" / "第001章" / "正文.md").read_bytes()
    store = ChapterStateStore(tmp_path)
    state = store.reopen_confirmed_quality_acceptance(
        1, content_hash=accepted_hash,
        violations=["quality_confirmed_forbidden_claim"],
        evidence="逐字引文确认突然新增能力",
    )
    assert state.source_status == "candidate"
    assert state.quality_status == "needs_review"
    assert state.accepted_hash == accepted_hash
    assert state.previous_accepted_hash == accepted_hash
    assert state.recover_required is True
    assert state.history[-1]["reason"] == "confirmed_quality_hard_violation_reopened"
    assert (tmp_path / "02_章节" / "第001章" / "正文.md").read_bytes() == body


def test_reopened_quality_is_not_restored_by_interrupted_rewrite_recovery(tmp_path):
    accepted_hash = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    store.reopen_confirmed_quality_acceptance(
        1, content_hash=accepted_hash,
        violations=["quality_confirmed_forbidden_claim"], evidence="确认违规",
    )
    reopened = store.load(1)
    store.start_run(
        1, expected_version=reopened.version, run_id="run-after-reopen",
        fencing_token="token-after-reopen", lease_seconds=0,
    )
    result = store.recover_chapter(1)
    state = store.load(1)
    assert state.source_status == "candidate"
    assert state.quality_status != "accepted_ai"
    assert state.quality_status in {"generating", "inspecting", "needs_review"}
    assert state.disposition != "tolerated"
    assert result["action"] != "repaired"
    assert state.history[-1]["reason"] != "recover_previous_accepted_candidate"


def test_reopened_chapter_new_failed_candidate_stays_needs_review(tmp_path):
    import json

    accepted_hash = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    store.reopen_confirmed_quality_acceptance(
        1, content_hash=accepted_hash,
        violations=["quality_confirmed_forbidden_claim"], evidence="确认违规",
    )
    reopened = store.load(1)
    running = store.start_run(
        1, expected_version=reopened.version, run_id="run-after-reopen",
        fencing_token="token-after-reopen", lease_seconds=60,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="run-after-reopen",
        fencing_token="token-after-reopen", content="新的失败候选正文",
    )
    report = tmp_path / "02_章节" / "第001章" / "质检报告.json"
    report.write_text(json.dumps({
        "accepted": False,
        "scores": {
            "passed": False, "score": 88,
            "source_hash": candidate.candidate_hash,
        },
        "inspection": {"rewrite_stopped_reason": "coverage_regressed"},
    }), encoding="utf-8")
    stored = store.load(1)
    stored.lease_expires_at = ""
    store._save_next_version(stored)
    result = store.recover_chapter(1)
    state = store.load(1)
    assert result["action"] == "rejected_candidate_closed"
    assert state.source_status == "candidate"
    assert state.quality_status == "needs_review"
    assert state.accepted_hash == accepted_hash
    assert state.candidate_hash == candidate.candidate_hash


def test_reopen_requires_matching_hash_and_confirmed_blocker(tmp_path):
    accepted_hash = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    with pytest.raises(QualityHashConflictError):
        store.reopen_confirmed_quality_acceptance(
            1, content_hash="0" * 64,
            violations=["quality_confirmed_forbidden_claim"],
        )
    with pytest.raises(ValueError, match="confirmed_quality_blocker_required"):
        store.reopen_confirmed_quality_acceptance(
            1, content_hash=accepted_hash, violations=[],
        )
    state = store.load(1)
    assert state.source_status == "accepted_user"
    assert state.quality_status == "passed"
