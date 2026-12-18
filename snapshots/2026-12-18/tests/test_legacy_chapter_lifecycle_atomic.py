"""Failed acceptance must not leave a half-mutated in-memory chapter state."""

from __future__ import annotations

from dataclasses import replace

import pytest

from core.chapter_lifecycle import ChapterState, IllegalStateTransitionError


def test_illegal_ai_transition_restores_quality_and_previous_hash():
    state = ChapterState(
        chapter_num=1,
        quality_status="unverified",
        source_status="accepted_user",
        accepted_hash="old-hash",
    )
    before = state.to_dict()

    with pytest.raises(IllegalStateTransitionError):
        state.mark_accepted("new-hash", accepted_by="ai")

    assert state.to_dict() == before


def test_review_rejection_does_not_leave_history_or_touch_timestamp():
    state = ChapterState(
        chapter_num=1,
        quality_status="inspecting",
        source_status="candidate",
    )
    before = state.to_dict()

    with pytest.raises(IllegalStateTransitionError):
        state.mark_accepted("new-hash", accepted_by="ai")

    assert state.to_dict() == before


def test_successful_acceptance_still_updates_both_axes():
    state = ChapterState(chapter_num=1, quality_status="passed", source_status="candidate")

    state.mark_accepted("new-hash", accepted_by="ai", score=90)

    assert state.quality_status == "passed"
    assert state.source_status == "accepted_ai"
    assert state.accepted_hash == "new-hash"
    assert state.score == 90
    assert replace(state).chapter_num == 1
