"""R3-continuation：accepted 提交后消费回执/发布回执崩溃窗口。"""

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


def _accepted_fixture(tmp_path, operation: str, content: str):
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


def _decision():
    return SimpleNamespace(
        passed=True, quality_status="passed", score=80,
        disposition=SimpleNamespace(value="passed"),
    )


def test_crash_after_commit_before_receipt_replay_does_not_duplicate_archives(tmp_path):
    import subprocess
    import sys

    layout, store, committed = _accepted_fixture(
        tmp_path, "op-crash-receipt", "崩溃窗口正文",
    )
    event_id = committed["event_id"]
    child = r'''
import os
import sys
from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber

project = sys.argv[1]
event_id = sys.argv[2]
sub = ChapterPersistenceSubscriber(project)
original = sub.ppm.commit_chapter_files

def commit_then_crash(files):
    assert original(files) is True
    os._exit(17)

sub.ppm.commit_chapter_files = commit_then_crash
payload = {
    "chapter_num": 1, "content": "崩溃窗口正文", "content_summary": "摘要",
    "title": "第一章", "quality": {"passed": True, "score": 80},
    "event_id": event_id, "timestamp": "2026-12-08T14:00:00",
}
sub.on_chapter_generated(**payload)
os._exit(18)
'''
    crashed = subprocess.run(
        [sys.executable, "-c", child, str(tmp_path), event_id],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert crashed.returncode == 17, crashed.stderr[-2000:]
    assert event_id not in store.load(1).consumed_events
    archive_dir = Path(layout.archive_dir(1))
    after_crash = {p.name for p in archive_dir.glob("*.旧版")}

    sub = ChapterPersistenceSubscriber(str(tmp_path))
    payload = _event(
        event_id=event_id, content="崩溃窗口正文",
        timestamp="2026-12-08T14:00:00",
    )
    assert sub.on_chapter_generated(**payload) is True
    after_replay = {p.name for p in archive_dir.glob("*.旧版")}

    assert after_replay == after_crash
    assert store.load(1).consumed_events == {event_id: event_id}


def test_application_service_replays_sixpiece_when_published_but_not_consumed(tmp_path):
    _layout, store, committed = _accepted_fixture(
        tmp_path, "op-published-unconsumed", "已发布未消费正文",
    )
    event_id = committed["event_id"]
    store.mark_event_published(1, event_id)
    controller = SimpleNamespace(event_bus=SimpleNamespace(publish=lambda *a, **kw: None))
    service = ChapterApplicationService(
        controller, {"task_id": "t", "project_dir": str(tmp_path)},
    )
    sixpiece = []
    progress = []
    service.record_temporary_rule = lambda *args: None
    service.persist_six_piece = lambda *args, **kwargs: sixpiece.append((args, kwargs))
    service.record_progress = lambda *args, **kwargs: progress.append(args)
    service.publish_accepted_events = lambda *args, **kwargs: None

    result = service._accepted_result(
        1, str(tmp_path), {"summary": "摘要"}, "已发布未消费正文", {}, _decision(),
        [], committed, True,
    )

    assert result.ok is True
    assert len(sixpiece) == 1
    assert sixpiece[0][1]["event_id"] == event_id
    assert progress == []


def test_bookrun_recovers_missing_sixpiece_when_published_but_not_consumed(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter

    layout, store, committed = _accepted_fixture(
        tmp_path, "op-bookrun-published", "BookRun发布未消费正文",
    )
    event_id = committed["event_id"]
    store.mark_event_published(1, event_id)
    assert not Path(layout.chapter_json_path(1)).exists()
    controller = SimpleNamespace(
        event_bus=SimpleNamespace(publish=lambda *a, **kw: None),
        progress_tracker=SimpleNamespace(update_progress=lambda **kw: True),
    )
    adapter = ActiveChainBookAdapter(controller, {"task_id": "t"}, project_dir=tmp_path)
    progress = []
    controller.progress_tracker.update_progress = lambda **kw: progress.append(kw) or True

    outcome = adapter._recover_accepted_outcome(store, store.load(1), 1)

    assert outcome["skip_reason"] == "already_accepted"
    assert Path(layout.chapter_json_path(1)).is_file()
    assert Path(layout.chapter_text_path(1)).is_file()
    assert list(Path(layout.chapter_dir(1)).glob("*前情*"))
    assert store.load(1).consumed_events.get(event_id) == event_id
    assert progress == []
    archives = {p.name for p in Path(layout.archive_dir(1)).glob("*.旧版")}
    adapter._recover_accepted_outcome(store, store.load(1), 1)
    assert progress == []
    assert {p.name for p in Path(layout.archive_dir(1)).glob("*.旧版")} == archives


def test_orphan_rollback_backup_is_archived_before_next_replace(tmp_path):
    from core.project_persistence_manager import get_persistence_manager

    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    target = chapter_dir / "正文.md"
    target.write_text("当前正文", encoding="utf-8")
    orphan = target.with_name(target.name + ".bak_rollback")
    orphan.write_text("崩溃前旧版必须保留", encoding="utf-8")
    ppm = get_persistence_manager(str(tmp_path))

    assert ppm.commit_chapter_files([(target, "新正文")]) is True

    archived = list((tmp_path / "system" / "backups" / "章节归档").rglob("*.旧版"))
    contents = {path.read_text(encoding="utf-8") for path in archived}
    assert {"崩溃前旧版必须保留", "当前正文"} <= contents
    assert not orphan.exists()


def test_bookrun_partial_sixpiece_preserves_existing_metadata(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter

    layout, store, committed = _accepted_fixture(
        tmp_path, "op-bookrun-partial", "部分缺失正文",
    )
    event_id = committed["event_id"]
    store.mark_event_published(1, event_id)
    chapter_dir = Path(layout.chapter_dir(1))
    chapter_dir.mkdir(parents=True, exist_ok=True)
    recap = chapter_dir / "前情叙述.txt"
    recap.write_text("原始摘要：修表匠与记者", encoding="utf-8")
    # 同版 chapter JSON 是整组工件的版本锚点；缺失 hash 的旧件必须重建。
    import hashlib
    import json

    accepted_hash = hashlib.sha256("部分缺失正文".encode()).hexdigest()
    Path(layout.chapter_json_path(1)).write_text(json.dumps({
        "chapter_num": 1, "summary": "原始摘要：修表匠与记者",
        "content_hash": accepted_hash,
    }), encoding="utf-8")
    controller = SimpleNamespace(
        event_bus=SimpleNamespace(publish=lambda *a, **kw: None),
        progress_tracker=SimpleNamespace(update_progress=lambda **kw: True),
    )
    adapter = ActiveChainBookAdapter(controller, {"task_id": "t"}, project_dir=tmp_path)

    adapter._recover_accepted_outcome(store, store.load(1), 1)

    assert recap.read_text(encoding="utf-8") == "原始摘要：修表匠与记者"
    assert Path(layout.chapter_json_path(1)).is_file()
    assert store.load(1).consumed_events.get(event_id) == event_id


def test_legacy_effect_key_is_stable_across_bookrun_recoveries(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter

    layout, store, committed = _accepted_fixture(
        tmp_path, "op-legacy-key", "无effect键正文",
    )
    state = store.load(1)
    state.effects.clear()
    state.processed_events.clear()
    store._save_next_version(state)
    controller = SimpleNamespace(
        event_bus=SimpleNamespace(publish=lambda *a, **kw: None),
        progress_tracker=SimpleNamespace(update_progress=lambda **kw: True),
    )
    adapter = ActiveChainBookAdapter(controller, {"task_id": "t"}, project_dir=tmp_path)
    progress = []
    controller.progress_tracker.update_progress = lambda **kw: progress.append(kw) or True

    first = adapter._recover_accepted_outcome(store, store.load(1), 1)
    second = adapter._recover_accepted_outcome(store, store.load(1), 1)

    assert first["skip_reason"] == second["skip_reason"] == "already_accepted"
    assert len(progress) == 1
