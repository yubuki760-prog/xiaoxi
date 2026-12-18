"""R3 二次复审：版本锚点、备份失败、回执失败与稳定事件键。"""

import json
from pathlib import Path

from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber


def _commit(tmp_path, operation, content):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.chapter_state_store import ChapterStateStore
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="t")
    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "t"}, 1, content,
        passed=True, quality_status="passed", explicit_rewrite=True,
        operation_id=operation, run_id=f"run-{operation}",
    )
    return layout, store, result


def _event(event_id, content, content_hash, **overrides):
    payload = {
        "chapter_num": 1, "content": content, "content_summary": "第二版真实摘要",
        "title": "第一章", "quality": {"passed": True, "score": 80},
        "event_id": event_id, "content_hash": content_hash,
        "timestamp": "2026-12-08T16:00:00", "only_missing": True,
    }
    payload.update(overrides)
    return payload


def test_stale_chapter_json_is_rebuilt_before_consumed(tmp_path):
    content = "第二版正文"
    layout, store, committed = _commit(tmp_path, "op-second", content)
    event_id = committed["event_id"]
    chapter_dir = Path(layout.chapter_dir(1))
    chapter_dir.mkdir(parents=True, exist_ok=True)
    old_json = Path(layout.chapter_json_path(1))
    old_json.write_text(json.dumps({
        "chapter_num": 1, "summary": "第一版摘要", "content_hash": "old-hash",
    }), encoding="utf-8")
    recap = chapter_dir / "前情叙述.txt"
    recap.write_text("第一版摘要", encoding="utf-8")
    sub = ChapterPersistenceSubscriber(str(tmp_path))

    assert sub.on_chapter_generated(**_event(event_id, content, committed["content_hash"])) is True

    current = json.loads(old_json.read_text(encoding="utf-8"))
    assert current["content_hash"] == committed["content_hash"]
    assert current["summary"] == "第二版真实摘要"
    assert "第二版真实摘要" in recap.read_text(encoding="utf-8")
    assert store.load(1).consumed_events.get(event_id) == event_id


def test_stale_event_cannot_overwrite_newer_accepted_body(tmp_path):
    layout, store, committed = _commit(tmp_path, "op-current", "当前accepted正文")
    event_id = committed["event_id"]
    sub = ChapterPersistenceSubscriber(str(tmp_path))

    result = sub.on_chapter_generated(**_event(event_id, "旧版正文", "old-hash"))

    assert result is False
    assert Path(layout.chapter_text_path(1)).read_text(encoding="utf-8-sig") == "当前accepted正文"
    assert event_id not in store.load(1).consumed_events


def test_consumed_receipt_failure_returns_false_and_marks_dirty(tmp_path, monkeypatch):
    content = "回执失败正文"
    layout, store, committed = _commit(tmp_path, "op-receipt-fail", content)
    sub = ChapterPersistenceSubscriber(str(tmp_path))

    def fail_receipt(*args, **kwargs):
        raise OSError("state lock unavailable")

    monkeypatch.setattr(sub._state_store(), "mark_event_processed", fail_receipt)
    result = sub.on_chapter_generated(**_event(
        committed["event_id"], content, committed["content_hash"], only_missing=False,
    ))

    assert result is False
    assert (tmp_path / "system" / "state_dirty.json").is_file()
    assert committed["event_id"] not in store.load(1).consumed_events


def test_unmarked_external_body_change_is_not_overwritten(tmp_path):
    layout, store, committed = _commit(tmp_path, "op-external", "accepted正文")
    body = Path(layout.chapter_text_path(1))
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text("作者手动修改的新正文", encoding="utf-8")
    sub = ChapterPersistenceSubscriber(str(tmp_path))

    result = sub.on_chapter_generated(**_event(
        committed["event_id"], "accepted正文", committed["content_hash"],
    ))

    assert result is False
    assert body.read_text(encoding="utf-8") == "作者手动修改的新正文"
    assert store.load(1).source_status == "locally_modified"


def test_consumed_event_replays_to_repair_deleted_chapter_json(tmp_path):
    layout, store, committed = _commit(tmp_path, "op-consumed-repair", "恢复缺件正文")
    event_id = committed["event_id"]
    sub = ChapterPersistenceSubscriber(str(tmp_path))
    payload = _event(event_id, "恢复缺件正文", committed["content_hash"], only_missing=False)
    assert sub.on_chapter_generated(**payload) is True
    assert store.load(1).consumed_events.get(event_id) == event_id
    Path(layout.chapter_json_path(1)).unlink()

    assert sub.on_chapter_generated(**payload) is True

    assert Path(layout.chapter_json_path(1)).is_file()
    current = json.loads(Path(layout.chapter_json_path(1)).read_text(encoding="utf-8"))
    assert current["content_hash"] == committed["content_hash"]


def test_backup_failure_aborts_before_replace_and_preserves_old_files(tmp_path, monkeypatch):
    from core.project_persistence_manager import get_persistence_manager

    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    first = chapter_dir / "正文.md"
    second = chapter_dir / "前情叙述.txt"
    first.write_text("A旧版", encoding="utf-8")
    second.write_text("B旧版", encoding="utf-8")
    ppm = get_persistence_manager(str(tmp_path))
    original = ppm._ccf_backup_existing

    def fail_second(path):
        if Path(path) == second:
            raise OSError("backup disk full")
        return original(path)

    monkeypatch.setattr(ppm, "_ccf_backup_existing", fail_second)
    ok = ppm.commit_chapter_files([(first, "A新版"), (second, "B新版")])

    assert ok is False
    assert first.read_text(encoding="utf-8") == "A旧版"
    assert second.read_text(encoding="utf-8") == "B旧版"


def test_legacy_same_hash_replay_uses_stable_event_key(tmp_path):
    content = "旧状态重放正文"
    _layout, store, committed = _commit(tmp_path, "", content)
    state = store.load(1)
    state.effects.clear()
    state.processed_events.clear()
    store._save_next_version(state)
    from core.chapter_generation_commit import commit_generated_chapter

    kwargs = dict(
        project_dir=str(tmp_path), task_plan={"task_id": "t"}, chapter=1,
        content=content, passed=True, quality_status="passed", explicit_rewrite=True,
    )
    first = commit_generated_chapter(**kwargs)
    second = commit_generated_chapter(**kwargs)

    assert first["event_id"] == second["event_id"]
    assert first["event_id"].endswith(f":accepted:{committed['content_hash']}")
