from __future__ import annotations

from core.self_healing import ResourceCleanupHandler


def test_any_failed_cleanup_callback_makes_recovery_fail():
    handler = ResourceCleanupHandler()
    handler.register_component("ok", lambda: True)
    handler.register_component("bad", lambda: False)

    success, message = handler.recover("memory", "out of memory", {})

    assert success is False
    assert "bad" in message
    assert "ok" in message or "gc" in message


def test_exception_in_one_cleanup_callback_makes_recovery_fail():
    handler = ResourceCleanupHandler()

    def boom():
        message = "locked"
        raise RuntimeError(message)

    handler.register_component("boom", boom)

    success, message = handler.recover("memory", "leak", {})

    assert success is False
    assert "locked" in message


def test_all_successful_cleanup_callbacks_pass():
    handler = ResourceCleanupHandler()
    handler.register_component("one", lambda: True)
    handler.register_component("two", lambda: True)

    success, message = handler.recover("memory", "oom", {})

    assert success is True
    assert "one" in message
    assert "two" in message
