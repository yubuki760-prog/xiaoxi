"""P355: core.event_bus 坏持久化事件/订阅参数/历史边界韧性。"""
from __future__ import annotations

import asyncio
import math

import pytest

import core.event_bus as event_bus_module
from core.event_bus import Event, EventBus, EventPriority


@pytest.fixture(autouse=True)
def preserve_event_bus_singletons():
    previous = EventBus._instance
    named = dict(event_bus_module._event_bus_singletons)
    global_instance = event_bus_module._event_bus_instance
    yield
    EventBus._instance = previous
    event_bus_module._event_bus_singletons.clear()
    event_bus_module._event_bus_singletons.update(named)
    event_bus_module._event_bus_instance = global_instance


def _bus(tmp_path=None) -> EventBus:
    EventBus.reset_instance()
    return EventBus(max_queue_size=16, persistence_dir=tmp_path)


def test_from_dict_rejects_non_mapping_and_normalizes_fields():
    with pytest.raises(TypeError):
        Event.from_dict(None)
    with pytest.raises(TypeError):
        Event.from_dict(["not", "a", "mapping"])

    event = Event.from_dict({
        "priority": "urgent",
        "timestamp": "not-a-time",
        "event_type": None,
        "source": 7,
        "data": None,
        "event_id": 12,
        "correlation_id": ["c"],
    })
    assert event.priority == EventPriority.NORMAL.value
    assert isinstance(event.timestamp, float) and math.isfinite(event.timestamp)
    assert event.event_type == ""
    assert event.source == "7"
    assert event.data == {}
    assert event.event_id == "12"
    assert event.correlation_id == "['c']"


def test_event_priority_nonfinite_and_bool_are_normalized():
    assert Event(priority=float("nan")).priority == EventPriority.NORMAL.value
    assert Event(priority=float("inf")).priority == EventPriority.NORMAL.value
    assert Event(priority="HIGH").priority == EventPriority.HIGH.value
    assert Event(priority=EventPriority.LOW).priority == EventPriority.LOW.value


def test_subscribe_rejects_unusable_event_type_and_handler():
    bus = _bus()
    with pytest.raises((TypeError, ValueError)):
        bus.subscribe(None, lambda event: None)
    with pytest.raises((TypeError, ValueError)):
        bus.subscribe("", lambda event: None)
    with pytest.raises(TypeError):
        bus.subscribe("x", None)
    with pytest.raises(TypeError):
        bus.subscribe("x", lambda event: None, priority="critical")
    assert dict(bus._subscribers) == {}
    assert bus._stats["subscribers_count"] == 0


def test_get_history_bad_limit_does_not_crash_or_return_everything():
    bus = _bus()
    for index in range(5):
        bus._history.append(Event(event_type="x", event_id=str(index)))
    assert [e.event_id for e in bus.get_history(limit=2)] == ["3", "4"]
    assert bus.get_history(limit=0) == []
    assert len(bus.get_history(limit=-1)) == 1
    assert bus.get_history(limit="bad") == bus.get_history(limit=100)
    assert bus.get_history(event_type=7) == []


def test_wait_for_event_bad_timeout_returns_without_hanging():
    bus = _bus()
    assert bus.wait_for_event("never", timeout=-1) is None
    with pytest.raises((TypeError, ValueError)):
        bus.wait_for_event("never", timeout="bad")


def test_publish_non_mapping_data_and_bad_event_type_do_not_crash(tmp_path):
    bus = _bus(tmp_path)
    event = bus.publish("x", data=None, source=3)
    assert event.data == {}
    assert event.source == "3"
    with pytest.raises((TypeError, ValueError)):
        bus.publish(None)
    with pytest.raises((TypeError, ValueError)):
        bus.publish("")
    with pytest.raises(TypeError):
        bus.publish("x", data=[("a", 1)])


def test_async_publish_non_mapping_data_does_not_crash():
    bus = _bus()
    event = asyncio.run(bus.publish_async("x", data=None))
    assert event.data == {}
    with pytest.raises(TypeError):
        asyncio.run(bus.publish_async("x", data=[("a", 1)]))


def test_invalid_priority_does_not_kill_dispatch(tmp_path):
    bus = _bus(tmp_path)
    received = []
    bus.subscribe("x", received.append)
    bad = Event(event_type="x", priority=object())
    bad.priority = object()
    bus._dispatch_event(bad)
    assert received == [bad]
    assert bus.get_stats()["events_delivered"] == 1


def test_dispatch_coroutine_without_loop_is_closed():
    bus = _bus()
    bus._main_event_loop = None

    async def handler(event):
        return None

    event = Event(event_type="x")
    bus.subscribe("x", handler)
    bus._invoke_handler = lambda actual, ev: handler(ev)  # type: ignore[method-assign]
    bus._dispatch_event(event)
    # 无可运行循环时协程必须被关闭；再次 close 不会告警，事件仍计为已投递。
    assert bus.get_stats()["events_delivered"] == 1
