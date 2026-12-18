"""Task6：短批次共享 CAS 提交；旧稿/用户稿不会被自动续写覆盖。"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from core.chapter_generation_commit import commit_generated_chapter
from core.chapter_lifecycle import ChapterState
from core.chapter_state_store import ChapterStateStore
from core.project_layout import ProjectLayout


def decision(passed=True):
    return SimpleNamespace(
        passed=passed, quality_status="passed" if passed else "failed",
        score=88, disposition=SimpleNamespace(value="passed" if passed else "blocked"),
        l0_violations=[],
    )


def test_existing_accepted_state_commits_candidate_and_projection(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    # 显式重写把 legacy 状态带入 candidate 后可提交。
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "新正文", decision(),
        explicit_rewrite=True, run_id="batch-test",
    )
    assert result["accepted"] is True
    assert result["content_hash"]
    current = store.load(1)
    assert current.source_status == "accepted_ai"
    assert current.accepted_hash == result["content_hash"]
    assert current.processed_events == {"batch-test:1:accepted": "batch-test:1:accepted"}
    assert layout.chapter_text_path(1)
    assert "新正文" in open(layout.chapter_text_path(1), encoding="utf-8-sig").read()


def test_legacy_automatic_continuation_does_not_overwrite(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "新正文", decision(), run_id="auto",
    )
    assert result["accepted"] is False
    assert result["error_type"] == "legacy_requires_explicit_rewrite"
    assert "旧稿" in open(layout.chapter_text_path(1), encoding="utf-8-sig").read()


def test_best_candidate_can_replace_known_last_attempt_projection(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    from core.chapter_lifecycle import content_sha256

    body = Path(layout.chapter_text_path(1))
    body.write_text("末轮较差稿", encoding="utf-8")
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "最佳稿", decision(),
        attempt_hashes=[content_sha256("末轮较差稿")],
        explicit_rewrite=True, run_id="best",
    )
    assert result["accepted"] is True
    assert "最佳稿" in body.read_text(encoding="utf-8")


def test_unknown_projection_blocks_cas_instead_of_deleting_user_edit(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    body = Path(layout.chapter_text_path(1))
    body.write_text("生成期间用户未知修改", encoding="utf-8")
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "新稿", decision(),
        attempt_hashes=["known-other-hash"], explicit_rewrite=True, run_id="conflict",
    )
    assert result["accepted"] is False
    assert result["error_type"] == "state_commit_failed"
    assert "ExternalModificationError" in result["state_error"]
    assert body.read_text(encoding="utf-8") == "生成期间用户未知修改"


def test_locally_modified_never_overwritten(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store._write_state(ChapterState(
        chapter_num=1, task_id="t", source_status="locally_modified",
        current_content_sha256="user-hash", version=1,
    ))
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "新正文", decision(),
        explicit_rewrite=True, run_id="rewrite",
    )
    assert result["accepted"] is False
    assert result["error_type"] == "external_modification"
