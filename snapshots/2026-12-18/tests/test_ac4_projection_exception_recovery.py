"""AC4 投影失败身份与持久化异常后的可重放恢复。"""


def test_projection_failure_result_preserves_accepted_event_identity(tmp_path, monkeypatch):
    from core import chapter_generation_commit as commit_module
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    monkeypatch.setattr(
        ChapterStateStore, "install_projections",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("disk full")),
    )
    monkeypatch.setattr(commit_module, "_mark_projection_degraded", lambda *args: None)

    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "投影失败正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-projection-fail", run_id="run-projection-fail",
    )
    assert result["accepted"] is True
    assert result["event_id"] == "op-projection-fail:1:accepted"
    assert result["effect_key"] == result["event_id"]


def test_unexpected_persistence_exception_saves_replayable_event(tmp_path, monkeypatch):
    from core.chapter_dirty_recovery import replay_dirty_compensations
    from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber

    subscriber = ChapterPersistenceSubscriber(str(tmp_path))
    original = subscriber._process_event_data

    def fail_once(data):
        if not getattr(subscriber, "_failed_once", False):
            subscriber._failed_once = True
            raise OSError("unexpected disk failure")
        return original(data)

    monkeypatch.setattr(subscriber, "_process_event_data", fail_once)
    event = {
        "chapter_num": 1, "content": "异常后可恢复正文", "content_summary": "摘要",
        "title": "第一章", "quality": {"passed": True, "score": 80},
        "event_id": "evt-unexpected-replay",
    }
    assert subscriber.on_chapter_generated(**event) is False
    assert (tmp_path / "system" / "state_dirty.json").is_file()

    assert replay_dirty_compensations(str(tmp_path)) is True
    assert not (tmp_path / "system" / "state_dirty.json").exists()
    assert (tmp_path / "02_章节" / "第001章" / "正文.md").read_text(encoding="utf-8") == "异常后可恢复正文"
