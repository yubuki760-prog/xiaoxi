"""复查回归：应用层 accepted 提交的重写/重放/恢复必须闭环。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.chapter_generation_commit import commit_generated_chapter
from core.chapter_lifecycle import content_sha256
from core.chapter_state_store import ChapterStateStore, EffectConflictError, ProjectionWriteError
from core.project_layout import ProjectLayout


def _project(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    return layout, store, {"task_id": "t"}


def _commit(root, plan, text, *, run_id="", attempts=None, operation_id=""):
    return commit_generated_chapter(
        str(root), plan, 1, text, passed=True, quality_status="passed",
        explicit_rewrite=True, run_id=run_id, attempt_hashes=attempts or [],
        operation_id=operation_id,
    )


def test_second_rewrite_gets_new_effect_and_commits(tmp_path):
    _, store, plan = _project(tmp_path)
    assert _commit(tmp_path, plan, "甲稿")["accepted"] is True
    second = _commit(tmp_path, plan, "乙稿")
    assert second["accepted"] is True, second
    assert store.load(1).source_status == "accepted_ai"


def test_same_content_replay_recovers_pending_derived_projections(tmp_path, monkeypatch):
    import core.projection_rebuilders as rebuilders

    _, store, plan = _project(tmp_path)
    first = _commit(tmp_path, plan, "同稿恢复")
    calls = []

    def fake_recover(project_dir, chapter):
        calls.append((str(project_dir), chapter))
        return [{"target": "chapter_card", "status": "current"}]

    monkeypatch.setattr(rebuilders, "recover_pending_projections", fake_recover)
    second = _commit(tmp_path, plan, "同稿恢复")
    assert second["accepted"] is True
    assert second["idempotent_replay"] is True
    assert second["derived_projections"] == [{"target": "chapter_card", "status": "current"}]
    assert calls == [(str(tmp_path), 1)]
    assert store.load(1).accepted_hash == first["content_hash"]


def test_same_content_replay_returns_accepted_without_state_damage(tmp_path):
    _, store, plan = _project(tmp_path)
    first = _commit(tmp_path, plan, "同稿")
    second = _commit(tmp_path, plan, "同稿")
    assert second["accepted"] is True, second
    assert second.get("idempotent_replay") is True
    state = store.load(1)
    assert state.source_status == "accepted_ai"
    assert not state.lease_owner
    assert state.accepted_hash == first["content_hash"]


def test_failed_commit_does_not_delete_current_projection(tmp_path):
    layout, _, plan = _project(tmp_path)
    first = _commit(tmp_path, plan, "甲稿", run_id="fixed", operation_id="fixed-op")
    body = Path(layout.chapter_text_path(1))
    second = _commit(
        tmp_path, plan, "乙稿", run_id="fixed", operation_id="fixed-op",
        attempts=[content_sha256("甲稿")],
    )
    assert second["accepted"] is False
    assert body.exists()
    assert body.read_text(encoding="utf-8-sig") == "甲稿"
    assert first["accepted"] is True


def test_candidate_with_previous_accepted_recovers_old_version(tmp_path):
    _, store, plan = _project(tmp_path)
    first = _commit(tmp_path, plan, "甲稿", run_id="r1", operation_id="r1")
    conflict = _commit(tmp_path, plan, "乙稿", run_id="r1", operation_id="r1")
    assert conflict["accepted"] is False
    state = store.load(1)
    # 构造旧实现遗留的“新候选已开始、accepted 尚未提交”状态。
    state.transition_source("candidate", reason="legacy_interrupted_rewrite")
    store._save_next_version(state)
    # 模拟生成器已把旧投影撤下；恢复必须能从上一 accepted 候选重装。
    Path(layout.chapter_text_path(1)).unlink() if (layout := ProjectLayout(str(tmp_path))) and Path(layout.chapter_text_path(1)).exists() else None
    result = store.recover_chapter(1)
    assert result["action"] == "repaired"
    assert store.load(1).accepted_hash == first["content_hash"]


def test_failed_quality_transition_preserves_previous_accepted_body(tmp_path):
    layout, store, plan = _project(tmp_path)
    first = _commit(tmp_path, plan, "甲稿", operation_id="op-old")
    second = commit_generated_chapter(
        str(tmp_path), plan, 1, "乙稿", passed=True,
        quality_status="needs_review", disposition="needs_review",
        explicit_rewrite=True, operation_id="op-new",
        attempt_hashes=[first["content_hash"]],
    )
    assert second["accepted"] is False
    body = Path(layout.chapter_text_path(1))
    assert body.exists(), "失败提交不得让上一正式正文从工作区消失"
    assert body.read_text(encoding="utf-8-sig") == "甲稿"
    assert store.load(1).accepted_hash == first["content_hash"]


def test_accepted_commit_survives_projection_failure_as_degraded(tmp_path, monkeypatch):
    _, store, plan = _project(tmp_path)
    original = ChapterStateStore.install_projections

    def fail_once(self, chapter, **kwargs):
        if not getattr(self, "_failed_once", False):
            self._failed_once = True
            raise ProjectionWriteError("simulated projection failure")
        return original(self, chapter, **kwargs)

    monkeypatch.setattr(ChapterStateStore, "install_projections", fail_once)
    result = _commit(tmp_path, plan, "新稿", operation_id="op-projection")
    assert result["accepted"] is True, result
    assert result["projection_status"] == "degraded"
    state = store.load(1)
    assert state.accepted_hash == result["content_hash"]
    assert state.source_status == "accepted_ai"
    assert state.recover_required is True


def test_event_id_cannot_be_rebound_to_different_effect(tmp_path):
    _, store, plan = _project(tmp_path)
    first = _commit(tmp_path, plan, "甲稿", operation_id="fixed-event")
    state = store.load(1)
    store.start_run(
        1, expected_version=state.version, run_id="run-2",
        fencing_token="token-2",
    )
    candidate = store.write_candidate(
        1, expected_version=state.version + 1, run_id="run-2",
        fencing_token="token-2", content="乙稿",
    )
    with pytest.raises(EffectConflictError):
        store.commit_candidate(
            1, expected_version=candidate.version, run_id="run-2",
            fencing_token="token-2", content_hash=candidate.candidate_hash,
            quality_status="passed", effect_key="other-effect",
            event_id="fixed-event:1:accepted",
        )
    assert store.load(1).accepted_hash == first["content_hash"]


def test_start_run_failure_is_structured_and_releases_nothing(tmp_path):
    _, store, plan = _project(tmp_path)
    state = store.load(1)
    store.start_run(
        1, expected_version=state.version, run_id="other-worker",
        fencing_token="other-token", lease_seconds=300,
    )
    blocked = _commit(tmp_path, plan, "丙稿")
    assert blocked["accepted"] is False
    assert blocked["error_type"] == "lease_held"
    assert "LeaseHeldError" in blocked.get("state_error", "")


def test_quality_rejection_releases_lease_and_allows_immediate_retry(tmp_path):
    _, store, plan = _project(tmp_path)
    rejected = commit_generated_chapter(
        str(tmp_path), plan, 1, "拒绝稿", passed=False,
        quality_status="blocked", explicit_rewrite=True,
        operation_id="op-reject", run_id="run-reject",
    )
    assert rejected["accepted"] is False
    state = store.load(1)
    assert not state.lease_owner
    assert not state.lease_expires_at
    retried = commit_generated_chapter(
        str(tmp_path), plan, 1, "修订稿", passed=True,
        quality_status="passed", explicit_rewrite=True,
        operation_id="op-retry", run_id="run-retry",
    )
    assert retried["accepted"] is True, retried
    assert store.load(1).source_status == "accepted_ai"
