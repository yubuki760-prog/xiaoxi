"""Task15：章节 state 旧数据迁移幂等、未来版本拒绝、正文零删除。"""

from __future__ import annotations

import json

import pytest

from core.chapter_lifecycle import ChapterState
from core.chapter_state_store import ChapterStateStore, StateUnavailableError
from core.project_layout import ProjectLayout


def test_v0_state_migrates_without_touching_body_and_is_idempotent(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.write_text("旧项目正文，必须原样保留", encoding="utf-8")
    store = ChapterStateStore(tmp_path)
    path = store.state_path(1)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = {
        "chapter_num": 1, "schema_version": 0, "status": "completed",
        "body_exists": True, "task_id": "old-task", "unknown_future_field": "keep-me",
    }
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    first = store.load_checked(1)
    assert first.checked and first.state is not None
    assert first.state.schema_version == 1
    assert first.state.source_status == "legacy_unverified"
    assert first.state.accepted_hash == ""
    assert body.read_text(encoding="utf-8") == "旧项目正文，必须原样保留"

    second = ChapterState.from_dict(first.state.to_dict())
    assert second.to_dict() == first.state.to_dict()


def test_future_schema_is_rejected_not_downgraded(tmp_path):
    raw = {
        "chapter_num": 1, "schema_version": 99,
        "source_status": "accepted_ai", "quality_status": "passed",
        "accepted_hash": "abc",
    }
    with pytest.raises(ValueError, match="UNSUPPORTED_SCHEMA|未来| higher"):
        ChapterState.from_dict(raw)


def test_corrupt_state_is_quarantined_and_body_preserved(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    body = tmp_path / "02_章节" / "第001章" / "正文.md"
    body.write_text("用户正文", encoding="utf-8")
    store = ChapterStateStore(tmp_path)
    path = store.state_path(1)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{broken", encoding="utf-8")

    checked = store.load_checked(1)
    assert checked.checked is False
    assert checked.quarantine_path
    assert body.read_text(encoding="utf-8") == "用户正文"
    with pytest.raises(StateUnavailableError):
        store.load(1)
