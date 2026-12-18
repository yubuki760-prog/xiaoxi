"""P40：dirty 文件快照只能提交到当前作品的章节目录。"""
from __future__ import annotations

from pathlib import Path

from core import chapter_dirty_recovery as recovery
from core.chapter_persistence_service import ChapterPersistenceSubscriber  # noqa: F401


def _run_retry(monkeypatch, tmp_path, files):
    calls = []

    class PPM:
        def commit_chapter_files(self, rebuilt):
            calls.append(rebuilt)
            return True

        def replay_dirty_state(self, handlers):
            return handlers["retry_commit_chapter_files"]({"files": files})

    monkeypatch.setattr(
        "core.project_persistence_manager.get_persistence_manager", lambda root: PPM()
    )
    monkeypatch.setattr(
        "core.chapter_persistence_service.ChapterPersistenceSubscriber",
        lambda root: None,
    )
    result = recovery.replay_dirty_compensations(str(tmp_path))
    return result, calls


def test_absolute_and_relative_chapter_paths_are_allowed(monkeypatch, tmp_path):
    absolute = tmp_path / "02_章节" / "第001章" / "正文.md"
    result, calls = _run_retry(monkeypatch, tmp_path, [
        {"path": str(absolute), "content": "正文"},
        {"path": "02_章节/第001章/chapter_001.json", "content": {"chapter_num": 1}},
    ])

    assert result is True
    assert len(calls) == 1
    assert Path(calls[0][0][0]) == absolute
    assert Path(calls[0][1][0]) == tmp_path / "02_章节" / "第001章" / "chapter_001.json"


def test_parent_traversal_is_rejected_before_commit(monkeypatch, tmp_path):
    result, calls = _run_retry(monkeypatch, tmp_path, [
        {"path": "02_章节/第001章/正文.md", "content": "合法"},
        {"path": "02_章节/../../outside.md", "content": "越界"},
    ])

    assert result is False
    assert calls == []


def test_absolute_path_outside_project_is_rejected(monkeypatch, tmp_path):
    outside = tmp_path.parent / "outside-dirty-recovery.md"
    result, calls = _run_retry(monkeypatch, tmp_path, [
        {"path": str(outside), "content": "越界"},
    ])

    assert result is False
    assert calls == []


def test_non_chapter_system_path_is_rejected(monkeypatch, tmp_path):
    result, calls = _run_retry(monkeypatch, tmp_path, [
        {"path": "system/task_plans/task.json", "content": {"tasks": []}},
    ])

    assert result is False
    assert calls == []
