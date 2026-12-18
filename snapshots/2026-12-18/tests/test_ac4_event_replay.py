"""R2 回归拆分：真实事件发布/消费回执。"""

from pathlib import Path
from types import SimpleNamespace

from core.chapter_application_service import ChapterApplicationService
from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber


def _event(**overrides):
    data = {
        "chapter_num": 1, "content": "旧生成稿", "content_summary": "摘要",
        "title": "第一章", "quality": {"passed": True, "score": 80},
    }
    data.update(overrides)
    return data


def test_accepted_replay_republishes_unconfirmed_event_without_lore_twice(tmp_path, monkeypatch):
    monkeypatch.setattr("core.accepted_artifact_recovery.accepted_artifacts_missing", lambda *a: False)
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    commit = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "accepted 正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-event", run_id="run-event",
    )
    assert commit["accepted"] is True
    event_id = f"t:1:accepted:{commit['content_hash']}"
    assert store.load(1).published_events == {}

    events = []
    bus = SimpleNamespace(publish=lambda name, **payload: events.append((name, payload)))
    service = ChapterApplicationService(
        SimpleNamespace(event_bus=bus), {"task_id": "t", "project_dir": str(tmp_path)},
    )
    decision = SimpleNamespace(
        passed=True, quality_status="passed", score=80,
        disposition=SimpleNamespace(value="passed"),
    )
    generation = {"summary": "摘要"}
    commit = {
        "content_hash": commit["content_hash"], "state_version": 1,
        "event_id": event_id,
    }
    lore = []
    sixpiece = []
    progress = []
    service.on_accepted = lambda *args: lore.append(args)
    service.record_temporary_rule = lambda *args: None

    def persist_and_mark_consumed(*args, **kwargs):
        sixpiece.append(args)
        # mock 掉订阅方落盘时，必须同时模拟其成功消费回执；
        # 不能再用 published 推断六件套已落盘。
        ChapterStateStore(tmp_path).mark_event_processed(1, event_id)

    service.persist_six_piece = persist_and_mark_consumed
    service.record_progress = lambda *args: progress.append(args)

    service._accepted_result(
        1, str(tmp_path), generation, "accepted 正文", {}, decision, [], commit, False,
    )
    assert len(events) == 2
    assert len(lore) == 1
    assert len(sixpiece) == 1 and len(progress) == 1
    assert store.load(1).published_events == {event_id: "published"}

    service._accepted_result(
        1, str(tmp_path), generation, "accepted 正文", {}, decision, [], commit, True,
    )
    assert len(events) == 2
    assert len(lore) == 1
    assert len(sixpiece) == 1 and len(progress) == 1


def test_real_duplicate_event_skips_all_side_effects_and_backups(tmp_path):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "事件正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-dup", run_id="run-dup",
    )
    assert result["accepted"] is True
    event_id = result["event_id"]
    sub = ChapterPersistenceSubscriber(str(tmp_path))
    payload = _event(event_id=event_id, content="事件正文")

    assert sub.on_chapter_generated(**payload) is True
    archives_after_first = list(Path(layout.archive_dir(1)).glob("*.旧版"))
    assert store.load(1).consumed_events == {event_id: event_id}
    assert sub.on_chapter_generated(**payload) is True
    assert list(Path(layout.archive_dir(1)).glob("*.旧版")) == archives_after_first
    assert store.load(1).version > result["state_version"]


def test_bookrun_recovery_republishes_and_rebuilds_sixpiece_before_return(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "第一次恢复正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-recover-old", run_id="run-recover-old",
    )
    committed = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, "恢复正文",
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id="op-recover", run_id="run-recover",
    )
    state = store.load(1)
    controller = SimpleNamespace(
        event_bus=SimpleNamespace(publish=lambda *args, **kwargs: None),
        progress_tracker=SimpleNamespace(update_progress=lambda **kwargs: True),
    )
    adapter = ActiveChainBookAdapter(controller, {"task_id": "t"}, project_dir=tmp_path)
    progress = []
    controller.progress_tracker.update_progress = lambda **kwargs: progress.append(kwargs) or True
    outcome = adapter._recover_accepted_outcome(store, state, 1)

    assert outcome["skip_reason"] == "already_accepted"
    assert store.load(1).published_events == {committed["event_id"]: "published"}
    chapter_dir = Path(layout.chapter_dir(1))
    assert list(chapter_dir.glob("*前情*"))
    assert list(chapter_dir.glob("chapter_001.json"))
    assert Path(layout.manuscript_chapter_path(1)).is_file()
    assert len(progress) == 1
    targets = {item["target"]: item for item in store.load(1).derived_invalidations}
    assert targets["chapter_card"]["status"] == "current"
    assert targets["vector_index"]["status"] == "current"
    assert targets["facts"]["status"] != "current"
    assert targets["foreshadow"]["status"] != "current"

    second = adapter._recover_accepted_outcome(store, store.load(1), 1)
    assert second["skip_reason"] == "already_accepted"
    assert len(progress) == 1
