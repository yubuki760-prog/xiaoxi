"""Disk cache mutation helpers must be callable from locked maintenance paths."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import pytest

import core.disk_cache_manager as cache_module
from core.disk_cache_manager import DiskCacheManager


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_module, "DATA_ACTIVE_DIR", str(tmp_path / "active"))
    monkeypatch.setattr(cache_module, "DATA_ARCHIVE_DIR", str(tmp_path / "archive"))
    return DiskCacheManager(log_callback=lambda *_args, **_kwargs: None)


def _call_with_timeout(cache: DiskCacheManager, method: Callable[..., Any], *args: Any) -> Any:
    outcome: dict[str, Any] = {}

    def run() -> None:
        try:
            outcome["value"] = method(*args)
        except Exception as exc:  # pragma: no cover - surfaced in main thread
            outcome["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout=3)
    assert not thread.is_alive(), f"{getattr(method, '__name__', 'cache operation')} deadlocked"
    if "error" in outcome:
        raise outcome["error"]
    return outcome.get("value")


def test_expired_get_does_not_deadlock(cache):
    assert cache.set("session", {"messages": []}, compress=False, ttl_seconds=-1)

    value = _call_with_timeout(cache, cache.get, "session")

    assert value is None
    assert "session" not in cache.cache_index


def test_cleanup_expired_does_not_deadlock(cache):
    assert cache.set("expired", "value", ttl_seconds=-1)

    cleaned = _call_with_timeout(cache, cache.cleanup_expired)

    assert cleaned == 1
    assert cache.cache_index == {}


def test_clear_does_not_deadlock(cache):
    assert cache.set("topic", [{"role": "user"}], compress=False)

    removed = _call_with_timeout(cache, cache.clear)

    assert removed >= 1
    assert cache.cache_index == {}


def test_valid_value_round_trip(cache):
    assert cache.set("chapter:1", {"content": "正文"}, compress=True)

    assert cache.get("chapter:1") == {"content": "正文"}


def test_invalid_index_payload_starts_empty(tmp_path, monkeypatch):
    active = tmp_path / "active"
    active.mkdir()
    (active / "cache_index.bin").write_bytes(cache_module.pickle.dumps([]))
    monkeypatch.setattr(cache_module, "DATA_ACTIVE_DIR", str(active))
    monkeypatch.setattr(cache_module, "DATA_ARCHIVE_DIR", str(tmp_path / "archive"))

    manager = DiskCacheManager(log_callback=lambda *_args, **_kwargs: None)

    assert manager.cache_index == {}


def test_delete_never_uses_index_path_outside_cache(cache, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("must survive", encoding="utf-8")
    cache.cache_index["tampered"] = {"filepath": str(outside)}

    assert cache.delete("tampered") is True
    assert outside.is_file()
    assert "tampered" not in cache.cache_index
