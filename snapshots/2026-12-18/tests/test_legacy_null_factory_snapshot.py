"""NullObjectFactory statistics must use stable, synchronized snapshots."""

from __future__ import annotations

from core.null_objects import NullObjectFactory


def test_stats_snapshot_is_consistent_and_detached() -> None:
    factory = NullObjectFactory()
    dummy = factory.get("ProgressTracker")
    factory.register_real("MemoryGraph", object())

    stats = factory.get_stats()
    assert stats["registered_real"] == ["MemoryGraph"]
    assert stats["dummy_instances"] == ["ProgressTracker"]
    assert "ProgressTracker" in stats["details"]

    factory.register_real("EventTracker", object())
    factory.unregister("MemoryGraph")
    dummy._call_stats["ProgressTracker"] = {"count": 2, "last_warn": 0.0}
    later = factory.get_stats()

    assert stats["registered_real"] == ["MemoryGraph"]
    assert later["registered_real"] == ["EventTracker"]
    assert later["total_dummy_calls"] == 2


def test_real_registry_is_read_while_factory_lock_is_held() -> None:
    factory = NullObjectFactory()
    factory.register_real("MemoryGraph", object())
    real_objects = factory._real_objects
    real_lock = factory._lock
    original_keys = real_objects.keys

    class LockCheckingDict(dict):
        def keys(self):
            assert real_lock.locked(), "real registry must be copied under factory lock"
            return original_keys()

    factory._real_objects = LockCheckingDict(real_objects)
    try:
        stats = factory.get_stats()
    finally:
        factory._real_objects = real_objects

    assert stats["registered_real"] == ["MemoryGraph"]
