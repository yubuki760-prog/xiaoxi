"""Task 5a：章节双轴状态机、迁移、前情/导出与版本语义。"""

from __future__ import annotations

import pytest

from core.chapter_lifecycle import (
    QUALITY_STATES,
    QUALITY_TRANSITIONS,
    SOURCE_STATES,
    SOURCE_TRANSITIONS,
    ChapterState,
    IllegalStateTransitionError,
    content_sha256,
    legacy_chapter_state,
)


def test_quality_and_source_axes_are_independent() -> None:
    state = ChapterState(chapter_num=1, quality_status="passed", source_status="candidate")
    assert state.can_use_as_context() is False
    assert state.exportable(include_unverified=True) is False

    state.transition_source("accepted_ai", reason="cas")
    assert state.can_use_as_context() is True
    assert state.exportable(include_unverified=False) is True
    assert state.quality_status == "passed"


def test_locally_modified_is_not_forced_into_quality_enum() -> None:
    state = legacy_chapter_state(3, "用户手改正文")
    state.mark_locally_modified(content_sha256("用户手改正文"))

    assert state.source_status == "locally_modified"
    assert state.quality_status == "unverified"
    assert state.can_use_as_context() is True
    assert state.exportable(include_unverified=False) is False
    assert state.exportable(include_unverified=True) is True


@pytest.mark.parametrize("failure_stage", ["mark", "save"])
def test_external_body_version_record_failure_is_traced(
    tmp_path, monkeypatch, failure_stage,
) -> None:
    from types import SimpleNamespace

    from core import fallback_trace
    from core.chapter_artifact_recovery import accepted_body_write_block_reason

    accepted = "已接受正文"
    state = ChapterState(chapter_num=1, quality_status="passed", source_status="candidate")
    state.mark_accepted(content_sha256(accepted), accepted_by="ai")
    body = tmp_path / "chapter.md"
    body.write_text("用户外部修改", encoding="utf-8")
    saved = []

    def fail_save(_state) -> None:
        raise OSError("模拟状态盘写入失败")

    store = SimpleNamespace(_save_next_version=fail_save if failure_stage == "save" else saved.append)
    notes = []

    def record_note(context, exc=None, *, hint="") -> None:
        notes.append((context, exc, hint))

    if failure_stage == "mark":
        def fail_mark(_hash) -> None:
            raise RuntimeError("模拟本地状态标记失败")

        monkeypatch.setattr(state, "mark_locally_modified", fail_mark)
    monkeypatch.setattr(fallback_trace, "note_quiet_fallback", record_note)

    reason = accepted_body_write_block_reason(state, store, body, accepted)

    assert reason == "external_body_modification_preserved"
    assert len(notes) == 1
    context, exc, hint = notes[0]
    assert "chapter_artifact_recovery" in context
    assert isinstance(exc, RuntimeError if failure_stage == "mark" else OSError)
    assert "外部正文" in hint
    if failure_stage == "mark":
        assert saved == []


def test_needs_review_blocks_context_even_if_source_legacy() -> None:
    state = legacy_chapter_state(2, "旧稿")
    state.transition_quality("needs_review")
    assert state.can_use_as_context() is False
    assert state.exportable(include_unverified=True) is False


def test_candidate_cannot_accept_without_hash_and_review_cannot_auto_accept() -> None:
    state = ChapterState(chapter_num=1, quality_status="inspecting", source_status="candidate")
    with pytest.raises(ValueError):
        state.mark_accepted("")

    state.transition_quality("needs_review")
    with pytest.raises(IllegalStateTransitionError):
        state.mark_accepted("hash-a", accepted_by="ai")

    state.mark_accepted("hash-a", accepted_by="user")
    assert state.source_status == "accepted_user"
    assert state.accepted_hash == "hash-a"


def test_ai_accepted_best_hash_and_previous_version_preserved() -> None:
    state = ChapterState(chapter_num=1, quality_status="passed", source_status="candidate")
    state.mark_accepted("hash-best", score=91, disposition="PASSED", issue_codes=["I1"])
    assert state.accepted_hash == "hash-best"
    assert state.version == 0  # 纯领域对象不自行递增；仓储 CAS 成功时统一递增
    assert state.score == 91

    state.transition_quality("generating")
    state.transition_quality("passed")
    state.transition_source("candidate")
    state.mark_accepted("hash-next", accepted_by="user")
    assert state.previous_accepted_hash == "hash-best"
    assert state.accepted_hash == "hash-next"


def test_illegal_jump_rejected_and_expected_version_checked() -> None:
    state = ChapterState(chapter_num=1, quality_status="failed", source_status="draft")
    with pytest.raises(IllegalStateTransitionError):
        state.transition_quality("passed")
    with pytest.raises(Exception):
        state.transition_quality("generating", expected_version=99)


def test_legacy_migration_does_not_invent_accepted_candidate() -> None:
    raw = {
        "chapter_num": 4, "status": "completed", "body_exists": True,
        "current_content_sha256": "abc",
    }
    state = ChapterState.from_dict(raw)
    assert state.source_status == "legacy_unverified"
    assert state.accepted_hash == ""
    assert state.candidate_hash == ""
    assert state.quality_status == "unverified"


def test_round_trip_is_stable_and_schema_version_present() -> None:
    state = legacy_chapter_state(5, "正文")
    data = state.to_dict()
    restored = ChapterState.from_dict(data)
    assert restored.to_dict() == data
    assert restored.schema_version == 1
    assert restored.current_content_sha256 == content_sha256("正文")


@pytest.mark.parametrize("old", sorted(QUALITY_STATES))
@pytest.mark.parametrize("new", sorted(QUALITY_STATES))
def test_full_quality_transition_matrix(old: str, new: str) -> None:
    state = ChapterState(chapter_num=1, quality_status=old, source_status="draft")
    allowed = new == old or new in QUALITY_TRANSITIONS.get(old, set())
    if allowed:
        state.transition_quality(new)
        assert state.quality_status == new
    else:
        with pytest.raises(IllegalStateTransitionError):
            state.transition_quality(new)


@pytest.mark.parametrize("old", sorted(SOURCE_STATES))
@pytest.mark.parametrize("new", sorted(SOURCE_STATES))
def test_full_source_transition_matrix(old: str, new: str) -> None:
    accepted_hash = "hash-old" if old in {"accepted_ai", "accepted_user"} else ""
    state = ChapterState(
        chapter_num=1, quality_status="passed", source_status=old,
        accepted_hash=accepted_hash,
    )
    allowed = new == old or new in SOURCE_TRANSITIONS.get(old, set())
    if allowed:
        state.transition_source(new)
        assert state.source_status == new
    else:
        with pytest.raises(IllegalStateTransitionError):
            state.transition_source(new)


def test_version_plan_revision_and_processed_event_survive_round_trip() -> None:
    state = ChapterState(
        chapter_num=8, version=12, plan_revision=34,
        processed_events={"evt-1": "applied"},
    )
    raw = dict(state.to_dict(), expected_version=99)
    restored = ChapterState.from_dict(raw)
    assert restored.version == 12
    assert not hasattr(restored, "expected_version")
    assert restored.plan_revision == 34
    assert restored.processed_events == {"evt-1": "applied"}
