"""chapter.completed 至少一次投递下，伏笔逾期副作用必须按 event_id 幂等。"""
from __future__ import annotations

from types import SimpleNamespace

from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


def _manager(monkeypatch):
    manager = object.__new__(ForeshadowingPayoffManager)
    manager._processed_chapter_events = {}
    manager.detect_overdue_seeds = lambda chapter: [SimpleNamespace(seed_id="seed-1")]
    published = []
    manager._publish_event = lambda name, **payload: published.append((name, payload))
    return manager, published


def test_same_event_id_is_processed_once(monkeypatch):
    manager, published = _manager(monkeypatch)
    payload = {"chapter_num": 3, "event_id": "event-abc", "content_hash": "hash-1"}
    manager._on_chapter_written(**payload)
    manager._on_chapter_written(**payload)
    assert len(published) == 1
    assert published[0][0] == "foreshadowing.overdue_seeds_detected"


def test_different_revision_of_same_chapter_is_not_suppressed():
    manager, published = _manager(None)
    manager._on_chapter_written(chapter_num=3, event_id="event-v1", content_hash="h1")
    manager._on_chapter_written(chapter_num=3, event_id="event-v2", content_hash="h2")
    assert len(published) == 2


def test_legacy_event_without_event_id_uses_chapter_content_hash_key():
    manager, published = _manager(None)
    manager._on_chapter_written(chapter_num=3, content_hash="h1")
    manager._on_chapter_written(chapter_num=3, content_hash="h1")
    manager._on_chapter_written(chapter_num=3, content_hash="h2")
    assert len(published) == 2


def test_failure_marks_nothing_and_dlq_retry_reprocesses():
    """副作用成功前不得标记已处理：失败不上吞、异常上抛进死信，重试须真正补偿。"""
    manager, published = _manager(None)
    calls = []

    def flaky(chapter):
        calls.append(chapter)
        if len(calls) == 1:
            raise RuntimeError("transient")
        return [SimpleNamespace(seed_id="seed-1")]

    manager.detect_overdue_seeds = flaky
    payload = {"chapter_num": 3, "event_id": "retry-event-1", "content_hash": "hash-1"}
    try:
        manager._on_chapter_written(**payload)
    except RuntimeError:
        pass
    else:
        raise AssertionError("首次失败必须上抛让总线进死信队列")
    assert "retry-event-1" not in manager._processed_chapter_events
    manager._on_chapter_written(**payload)  # 死信重试
    assert len(calls) == 2
    assert len(published) == 1
    manager._on_chapter_written(**payload)  # 成功后的重复事件仍须幂等
    assert len(calls) == 2
    assert len(published) == 1


def test_concurrent_same_event_id_is_single_flight():
    """并发同 event_id 只允许一个进入处理，不得重复产生副作用。"""
    import threading

    manager, _published = _manager(None)
    started = threading.Event()
    release = threading.Event()
    calls = []

    def slow(chapter):
        calls.append(chapter)
        started.set()
        release.wait(5)
        return []

    manager.detect_overdue_seeds = slow
    payload = {"chapter_num": 3, "event_id": "concurrent-1", "content_hash": "h"}
    worker = threading.Thread(target=manager._on_chapter_written, kwargs=payload)
    worker.start()
    try:
        assert started.wait(5)
        manager._on_chapter_written(**payload)  # 并发重复投递
        assert calls == [3]
    finally:
        release.set()
        worker.join(5)
    assert calls == [3]
    manager._on_chapter_written(**payload)  # 完成后的重复仍幂等
    assert calls == [3]
