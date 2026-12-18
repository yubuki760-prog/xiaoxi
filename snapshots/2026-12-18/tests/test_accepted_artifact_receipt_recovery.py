"""consumed/published 回执不能阻止当前版缺失工件恢复。"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from core.chapter_application_service import ChapterApplicationService


def _committed(tmp_path, operation, content):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    committed = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, content,
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id=operation, run_id=f"run-{operation}",
    )
    return layout, store, committed


def _publish(tmp_path, store, committed, content):
    from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber

    event_id = committed["event_id"]
    assert ChapterPersistenceSubscriber(str(tmp_path)).on_chapter_generated(
        chapter_num=1, content=content, content_summary="真实摘要", title="第一章",
        quality={"passed": True, "score": 80}, event_id=event_id,
        content_hash=committed["content_hash"],
    ) is True
    store.mark_event_published(1, event_id)


def _decision():
    return SimpleNamespace(
        passed=True, quality_status="passed", score=80,
        disposition=SimpleNamespace(value="passed"),
    )


def test_consumed_replay_repairs_missing_chapter_json_without_progress(tmp_path):
    content = "已消费但chapter JSON丢失的恢复正文"
    layout, store, committed = _committed(tmp_path, "op-consumed-json", content)
    _publish(tmp_path, store, committed, content)
    json_path = layout.chapter_json_path(1)
    Path(json_path).unlink()
    service = ChapterApplicationService(
        SimpleNamespace(event_bus=SimpleNamespace(publish=lambda *a, **k: None)),
        {"task_id": "t", "project_dir": str(tmp_path)},
    )
    progress_calls = []
    service.record_progress = lambda *args: progress_calls.append(args)
    service.publish_accepted_events = lambda *args, **kwargs: None

    service._accepted_result(
        1, str(tmp_path), {"summary": "真实摘要"}, content, {}, _decision(), [],
        dict(committed, idempotent_replay=True), True,
    )

    assert Path(json_path).is_file()
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    assert data["content_hash"] == committed["content_hash"]
    assert progress_calls == []


def test_bookrun_recovery_repairs_missing_recap_without_progress(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter

    content = "BookRun恢复时前情摘要丢失的正文"
    layout, store, committed = _committed(tmp_path, "op-bookrun-recap", content)
    _publish(tmp_path, store, committed, content)
    recap = Path(layout.chapter_recap_path(1))
    recap.unlink()
    adapter = ActiveChainBookAdapter(
        SimpleNamespace(event_bus=SimpleNamespace(publish=lambda *a, **k: None)),
        {"task_id": "t"}, project_dir=tmp_path,
    )
    progress_calls = []
    original = ChapterApplicationService.record_progress
    ChapterApplicationService.record_progress = lambda *args, **kwargs: progress_calls.append(args)
    try:
        adapter._recover_accepted_outcome(store, store.load(1), 1)
    finally:
        ChapterApplicationService.record_progress = original

    assert recap.is_file()
    assert recap.read_text(encoding="utf-8-sig").strip()
    assert progress_calls == []
