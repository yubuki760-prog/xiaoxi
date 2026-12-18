"""P39：StubOutlineManager 跨任务隔离与路径安全。"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from core.outline_stub import StubOutlineManager


def _outline(title: str, chapter: int = 1):
    return {
        "title": title,
        "total_chapters": 1,
        "chapters": [{"chapter_num": chapter, "title": title, "summary": title}],
    }


@pytest.fixture
def manager():
    return StubOutlineManager()


def test_get_and_generate_do_not_cross_task_outlines(manager):
    manager.write_outline("task-A", _outline("A书"))

    assert manager.get_outline("task-B").get("title") != "A书"

    manager.write_outline("task-B", _outline("B书"))
    assert manager.get_outline("task-A")["title"] == "A书"
    assert manager.get_outline("task-B")["title"] == "B书"
    assert manager.generate_outline({"task_id": "task-A"})["outline"]["title"] == "A书"
    assert manager.generate_outline({"task_id": "task-B"})["outline"]["title"] == "B书"


def test_chapter_mutations_stay_in_requested_task(manager):
    manager.write_outline("task-A", _outline("A书"))
    manager.write_outline("task-B", _outline("B书"))

    assert manager.update_chapter("task-A", 1, {"title": "A改"}) is True
    assert manager.get_chapter_outline("task-A", 1)["title"] == "A改"
    assert manager.get_chapter_outline("task-B", 1)["title"] == "B书"
    assert manager.remove_chapter("task-A", 1) is True
    assert manager.get_chapter_outline("task-B", 1) is not None


def test_version_history_and_rollback_are_task_scoped(manager):
    manager.write_outline("task-A", _outline("A旧"))
    manager.write_outline("task-A", _outline("A新"))
    manager.write_outline("task-B", _outline("B书"))

    assert len(manager.get_version_history("task-A")) == 2
    assert len(manager.get_version_history("task-B")) == 1
    assert manager.rollback_to_version(0, "task-A") is True
    assert manager.get_outline("task-A")["title"] == "A旧"
    assert manager.get_outline("task-B")["title"] == "B书"


def test_concurrent_writes_keep_each_task_history(manager):
    def write_task(task_id):
        for index in range(5):
            manager.write_outline(task_id, _outline(f"{task_id}-{index}"))

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(write_task, task_id) for task_id in ("task-A", "task-B")]
        for future in futures:
            future.result(timeout=10)

    assert len(manager.get_version_history("task-A")) == 5
    assert len(manager.get_version_history("task-B")) == 5
    assert manager.get_outline("task-A")["title"] == "task-A-4"
    assert manager.get_outline("task-B")["title"] == "task-B-4"


@pytest.mark.parametrize("task_id", ["../escape", "a/b", "a\\b", "..", "a?b", "a:b"])
def test_unsafe_task_id_is_rejected(manager, task_id):
    with pytest.raises(ValueError, match="task_id"):
        manager.get_outline_path(task_id)
    with pytest.raises(ValueError, match="task_id"):
        manager.get_outline(task_id)


def test_blank_legacy_task_and_duplicate_reorder_are_safe(manager):
    manager.write_outline("", _outline("旧空任务"))
    assert manager.get_outline("")["title"] == "旧空任务"
    assert manager.get_outline_path("").endswith("outline_.json")

    manager.write_outline("task-A", _outline("A书"))
    assert manager.reorder_chapters("task-A", [1, 1]) is False
    assert manager.get_outline("task-A")["chapters"][0]["title"] == "A书"


def test_persist_and_load_use_requested_task(manager, tmp_path, monkeypatch):
    monkeypatch.setattr(manager, "get_outline_path", lambda task_id: str(tmp_path / f"{task_id}.json"))
    manager.write_outline("task-A", _outline("A书"))
    manager.write_outline("task-B", _outline("B书"))

    assert manager.persist_outline("task-A")["success"] is True
    manager._current_outline = None
    manager._current_task_id = None

    assert manager.load_outline("task-A")["title"] == "A书"
    assert manager.get_outline("task-B").get("title") != "A书"
    assert manager.load_outline("task-B") is None
