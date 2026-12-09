"""R2 补偿窗口：发布/消费回执与投影失败事件身份。"""

from types import SimpleNamespace

from core.chapter_application_service import ChapterApplicationService


def test_unpublished_replay_compensates_sixpiece_and_progress_once(tmp_path):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    committed = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "补偿正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-compensate", run_id="run-compensate",
    )
    service = ChapterApplicationService(
        SimpleNamespace(event_bus=SimpleNamespace(publish=lambda *a, **k: None)),
        {"task_id": "t", "project_dir": str(tmp_path)},
    )
    decision = SimpleNamespace(
        passed=True, quality_status="passed", score=80,
        disposition=SimpleNamespace(value="passed"),
    )
    calls = []
    service.on_accepted = lambda *args: calls.append("lore")
    service.record_temporary_rule = lambda *args: None

    def persist_and_mark_consumed(*args, **kwargs):
        calls.append("sixpiece")
        ChapterStateStore(tmp_path).mark_event_processed(1, committed["event_id"])

    service.persist_six_piece = persist_and_mark_consumed
    service.record_progress = lambda *args: calls.append("progress")
    commit = dict(committed)

    service._accepted_result(
        1, str(tmp_path), {"summary": "摘要"}, "补偿正文", {}, decision, [], commit, True,
    )
    assert calls == ["sixpiece", "progress"]
    assert store.load(1).published_events == {committed["event_id"]: "published"}

    service._accepted_result(
        1, str(tmp_path), {"summary": "摘要"}, "补偿正文", {}, decision, [], commit, True,
    )
    assert calls == ["sixpiece", "progress"]


def test_consumed_but_unpublished_replay_only_republishes_and_progress(tmp_path):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    committed = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "已消费正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-consumed", run_id="run-consumed",
    )
    event_id = committed["event_id"]
    store.mark_event_processed(1, event_id)
    service = ChapterApplicationService(
        SimpleNamespace(event_bus=SimpleNamespace(publish=lambda *a, **k: None)),
        {"task_id": "t", "project_dir": str(tmp_path)},
    )
    decision = SimpleNamespace(
        passed=True, quality_status="passed", score=80,
        disposition=SimpleNamespace(value="passed"),
    )
    calls = []
    service.record_temporary_rule = lambda *args: calls.append("rule")
    service.persist_six_piece = lambda *args, **kwargs: calls.append("sixpiece")
    service.record_progress = lambda *args: calls.append("progress")

    service._accepted_result(
        1, str(tmp_path), {"summary": "摘要"}, "已消费正文", {}, decision, [],
        dict(committed), True,
    )
    assert calls == ["progress"]
    assert store.load(1).published_events == {event_id: "published"}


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
