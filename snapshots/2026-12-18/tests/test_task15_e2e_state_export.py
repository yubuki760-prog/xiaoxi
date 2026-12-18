"""Task15 端到端桩：提交→重复事件→用户修改→导出，全程不调真实 LLM。"""

from __future__ import annotations

from types import SimpleNamespace

from core.book_export_service import export_project
from core.chapter_generation_commit import commit_generated_chapter
from core.chapter_state_store import ChapterStateStore
from core.project_layout import ProjectLayout


def _decision(status="tolerated"):
    return SimpleNamespace(
        passed=True, quality_status=status, score=65,
        disposition=SimpleNamespace(value=status), l0_violations=[],
    )


def test_commit_duplicate_event_user_edit_and_export(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")

    committed = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "正式正文", _decision(),
        explicit_rewrite=True, run_id="e2e",
    )
    assert committed["accepted"] is True
    event_id = "e2e:1:accepted"
    store.mark_event_processed(1, event_id)
    assert store.preflight_event(1, "正式正文", event_id=event_id) == "duplicate_event"
    assert store.load(1).consumed_events == {event_id: event_id}

    from pathlib import Path

    body = Path(layout.chapter_text_path(1))
    body.write_text("用户亲自修改后的正文", encoding="utf-8")
    checked = store.recover_chapter(1)
    assert checked["action"] == "recover_required"
    assert store.load(1).source_status == "locally_modified"

    output = tmp_path / "export"
    result = export_project(
        tmp_path, output, include_unverified=True,
        formats=("md",), write_chapters=True,
    )
    assert result.success is True and result.complete is True
    assert result.exported == [1]
    assert result.manifest["chapters"][0]["source_status"] == "locally_modified"
    assert result.manifest["chapters"][0]["accepted_hash"] != result.manifest["chapters"][0]["current_content_sha256"]
    assert "用户亲自修改后的正文" in (output / "chapters" / "第001章.md").read_text(encoding="utf-8")
    assert body.read_text(encoding="utf-8") == "用户亲自修改后的正文"
