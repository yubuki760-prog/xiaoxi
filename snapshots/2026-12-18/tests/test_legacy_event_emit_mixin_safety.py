"""Regression coverage for shared event filtering and observer isolation."""

from __future__ import annotations

import threading
from collections import defaultdict
from typing import Any, cast

import pytest

from core.event_emit_mixin import EventEmitMixin, EventPriorityQueue


class RecordingBus:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    def publish(self, event_name: str, **kwargs) -> None:
        self.events.append((event_name, kwargs))


class Emitter(EventEmitMixin):
    def __init__(self) -> None:
        self.bus = RecordingBus()
        self._event_bus = self.bus


@pytest.fixture(autouse=True)
def isolated_global_state():
    with EventEmitMixin._interceptors_lock:
        old_interceptors = EventEmitMixin._global_interceptors
        EventEmitMixin._global_interceptors = defaultdict(list)
    EventEmitMixin.clear_event_history()
    EventEmitMixin.reset_stats()
    yield
    with EventEmitMixin._interceptors_lock:
        EventEmitMixin._global_interceptors = old_interceptors
    EventEmitMixin.clear_event_history()
    EventEmitMixin.reset_stats()


def test_active_matching_filter_blocks_only_its_target() -> None:
    emitter = Emitter()
    emitter.add_event_filter(event_name="chapter.generated")

    emitter._emit_event("chapter.generated", chapter=1)
    emitter._emit_event("chapter.saved", chapter=1)

    assert [name for name, _ in emitter.bus.events] == ["chapter.saved"]
    history = EventEmitMixin.get_event_history(limit=10)
    assert [(item["event_name"], item["handled"]) for item in history] == [
        ("chapter.generated", False),
        ("chapter.saved", True),
    ]


def test_disabled_filter_is_ignored_and_source_is_scoped() -> None:
    emitter = Emitter()
    emitter.add_event_filter(event_name="chapter.generated", enabled=False)
    emitter.add_event_filter(source_class="OtherEmitter")

    emitter._emit_event("chapter.generated")

    assert [name for name, _ in emitter.bus.events] == ["chapter.generated"]


def test_publish_failure_rate_includes_failed_attempts() -> None:
    class BrokenBus:
        def publish(self, event_name: str, **kwargs) -> None:
            message = "bus unavailable"
            raise RuntimeError(message)

    emitter = Emitter()
    emitter._emit_event("chapter.saved")
    emitter._event_bus = cast(Any, BrokenBus())
    emitter._emit_event("chapter.generated")

    stats = EventEmitMixin.get_emit_stats()
    assert stats["total_emitted"] == 1
    assert stats["total_failed"] == 1
    assert stats["fail_rate"] == 0.5


def test_history_limit_zero_returns_no_records() -> None:
    emitter = Emitter()
    emitter._emit_event("chapter.generated")

    assert EventEmitMixin.get_event_history(limit=0) == []
    assert len(EventEmitMixin.get_event_history(limit=1)) == 1


def test_interceptor_can_unregister_itself_without_deadlock() -> None:
    emitter = Emitter()
    entered = threading.Event()
    finished = threading.Event()

    def once_handler(event_name, kwargs) -> None:
        entered.set()
        emitter.unregister_interceptor(event_name, once_handler, phase="pre")
        finished.set()

    emitter.register_interceptor("chapter.generated", once_handler)
    worker = threading.Thread(
        target=emitter._emit_event,
        args=("chapter.generated",),
        daemon=True,
    )
    worker.start()

    assert entered.wait(1)
    assert finished.wait(1), "interceptor self-unregistration deadlocked"
    worker.join(1)
    assert not worker.is_alive()
    assert len(emitter.bus.events) == 1


def test_interceptor_registration_from_handler_does_not_deadlock() -> None:
    emitter = Emitter()
    finished = threading.Event()

    def registering_handler(event_name, kwargs) -> None:
        emitter.register_interceptor("post:*", lambda *_: None, phase="post")
        finished.set()

    emitter.register_interceptor("chapter.generated", registering_handler)
    worker = threading.Thread(
        target=emitter._emit_event,
        args=("chapter.generated",),
        daemon=True,
    )
    worker.start()

    assert finished.wait(1), "interceptor registration deadlocked"
    worker.join(1)
    assert not worker.is_alive()
    assert len(emitter.bus.events) == 1


def test_failing_callable_object_is_logged_without_escaping() -> None:
    class FailingHandler:
        def __call__(self, event_name, kwargs) -> None:
            message = "observer failed"
            raise RuntimeError(message)

    emitter = Emitter()
    emitter.register_interceptor("chapter.generated", FailingHandler())

    emitter._emit_event("chapter.generated")

    assert len(emitter.bus.events) == 1
    stats = EventEmitMixin.get_interceptor_stats()
    assert stats["pre:chapter.generated"][0]["error_count"] == 1


def test_priority_queue_rejects_invalid_capacity_without_silent_unbounded_memory() -> None:
    with pytest.raises(ValueError, match="max_size"):
        EventPriorityQueue(max_size=0)
    with pytest.raises(ValueError, match="max_size"):
        EventPriorityQueue(max_size=-1)
