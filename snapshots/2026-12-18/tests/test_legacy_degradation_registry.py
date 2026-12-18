"""Degradation reporting must survive malformed persisted/caller inputs."""

from __future__ import annotations

from typing import Any, cast

import pytest

from core.degradation_registry import (
    DegradationEvent,
    DegradationLevel,
    DegradationRegistry,
)


@pytest.fixture(autouse=True)
def _clear_events():
    DegradationRegistry.clear()
    yield
    DegradationRegistry.clear()


def test_count_by_level_ignores_unknown_level_value():
    DegradationRegistry._get_events_list().append(
        DegradationEvent("bad", "bad", level=cast(Any, "critical")),
    )
    DegradationRegistry.record("ok", "ok", level=DegradationLevel.LOW)

    counts = DegradationRegistry.count_by_level()

    assert counts == {"critical": 0, "important": 0, "medium": 0, "low": 1}


def test_health_check_skips_non_mapping_entries(monkeypatch):
    calls = []

    def fake_import(path):
        calls.append(path)
        message = "missing"
        raise ImportError(message)

    monkeypatch.setattr("importlib.import_module", fake_import)

    result = DegradationRegistry.health_check_modules(cast(Any, [
        None,
        "bad-entry",
        {"name": "valid", "import_path": "missing.module"},
    ]))

    assert calls == ["missing.module"]
    assert result["available"] == []
    assert [item["name"] for item in result["failed"]] == ["valid"]
    assert len(DegradationRegistry.get_events()) == 1


def test_health_check_summary_counts_only_mapping_entries(monkeypatch):
    monkeypatch.setattr("importlib.import_module", lambda _path: object())

    modules = cast(Any, [None, {"name": "ok", "import_path": "x"}])
    result = DegradationRegistry.health_check_modules(modules)

    assert result["available"] == ["ok"]
    assert "1/1个模块可用" in result["summary"]
