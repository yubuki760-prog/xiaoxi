"""Task 9 低冲突切片：引擎初始化幂等、能力诊断和关闭顺序。"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from core.engine_initializer import EngineInitializer, EngineSpec


class _Engine:
    def __init__(self, name: str, events: list[str], *, close_error: bool = False):
        self.name = name
        self.events = events
        self.close_error = close_error
        self.closed = False

    def shutdown(self) -> None:
        self.closed = True
        self.events.append(f"close:{self.name}")
        if self.close_error:
            message = f"{self.name} close failed"
            raise RuntimeError(message)


def _spec(key: str) -> EngineSpec:
    return EngineSpec(
        key=key,
        attr=f"_{key}",
        module=f"test.fake.{key}",
        factory="create",
        version="test-v1",
    )


@pytest.fixture
def initializer(tmp_path: Path, monkeypatch):
    events: list[str] = []
    instances: dict[str, _Engine] = {}
    host = SimpleNamespace()
    manager = EngineInitializer()
    manager.register_host(host, tmp_path)
    manager.register_engines([_spec("alpha"), _spec("beta")])

    def fake_build(spec: EngineSpec):
        if spec.key == "beta":
            message = "beta unavailable"
            raise RuntimeError(message)
        engine = _Engine(spec.key, events)
        instances[spec.key] = engine
        return engine

    monkeypatch.setattr(manager, "_build_instance", fake_build)
    return manager, host, events, instances


def test_initialize_twice_reuses_successful_instance_and_reports_failure(initializer):
    manager, host, _, instances = initializer

    first = manager.initialize_all()
    second = manager.initialize_all()

    assert first["alpha"]["status"] == "initialized"
    assert first["beta"]["status"] == "failed"
    assert second == first
    assert host._alpha is instances["alpha"]
    assert host._beta is None
    assert manager.get_initialization_count() == 1


def test_capability_diagnostic_contains_module_version_enabled_and_failure(initializer):
    manager, _, _, _ = initializer
    manager.initialize_all()

    diagnostic = manager.get_capability_report()

    assert diagnostic["stage"] == "engines"
    assert diagnostic["initialized"] is True
    assert diagnostic["initialization_count"] == 1
    assert [item["key"] for item in diagnostic["capabilities"]] == ["alpha", "beta"]
    alpha, beta = diagnostic["capabilities"]
    _assert_capability(alpha, enabled=True, close_order=1)
    _assert_capability(beta, enabled=False, close_order=None)
    assert "beta unavailable" in beta["degraded_reason"]


def _assert_capability(capability, *, enabled: bool, close_order: int | None) -> None:
    assert capability["enabled"] is enabled
    assert capability["module"].startswith("test.fake.")
    assert capability["version"] == "test-v1"
    assert capability["close_order"] == close_order


def test_shutdown_is_reverse_order_idempotent_and_reports_errors(initializer):
    manager, host, events, instances = initializer
    manager.register_engines([_spec("alpha")])
    manager.initialize_all()

    first = manager.shutdown()
    second = manager.shutdown()

    assert events == ["close:alpha"]
    assert instances["alpha"].closed is True
    assert first["status"] == "stopped"
    assert first["closed"] == ["alpha"]
    assert second == {"status": "already_stopped", "closed": [], "errors": []}
    assert host._alpha is None
    diagnostic = manager.get_capability_report()
    assert diagnostic["shutdown"]["status"] == "stopped"
    assert diagnostic["shutdown"]["closed"] == ["alpha"]


def test_shutdown_continues_after_close_error_and_is_not_repeated(tmp_path, monkeypatch):
    events: list[str] = []
    host = SimpleNamespace()
    manager = EngineInitializer()
    manager.register_host(host, tmp_path)
    manager.register_engines([_spec("first"), _spec("second")])

    engines = {
        "first": _Engine("first", events, close_error=True),
        "second": _Engine("second", events),
    }
    monkeypatch.setattr(manager, "_build_instance", lambda spec: engines[spec.key])
    manager.initialize_all()
    capabilities = manager.get_capability_report()["capabilities"]
    assert {item["key"]: item["close_order"] for item in capabilities} == {
        "first": 2, "second": 1,
    }

    result = manager.shutdown()

    assert events == ["close:second", "close:first"]
    assert result["closed"] == ["second", "first"]
    assert result["errors"] == ["first: first close failed"]
    assert manager.shutdown()["status"] == "already_stopped"


def test_failed_capability_has_no_close_order_and_empty_initializer_rejected(initializer):
    manager, _, _, _ = initializer
    manager.register_engines([_spec("beta")])

    with pytest.raises(RuntimeError, match=r"尚未|未注册"):
        EngineInitializer().initialize_all()

    manager.initialize_all()
    report = manager.get_capability_report()
    assert report["initialized"] is True
    assert report["capabilities"][0]["enabled"] is False
    assert report["capabilities"][0]["close_order"] is None
    assert report["shutdown"] == {"status": "not_started", "closed": [], "errors": []}


@pytest.mark.parametrize("retries", ["bad", None, float("nan"), 0, -3])
def test_invalid_max_retries_falls_back_to_one_attempt(initializer, monkeypatch, retries):
    manager, _, _, _ = initializer
    calls = {"alpha": 0, "beta": 0}
    original_build = manager._build_instance

    def counted_build(spec):
        calls[spec.key] += 1
        return original_build(spec)

    monkeypatch.setattr(manager, "_build_instance", counted_build)

    states = manager.initialize_all(max_retries=retries)

    assert states["alpha"]["status"] == "initialized"
    assert states["beta"]["status"] == "failed"
    assert calls == {"alpha": 1, "beta": 1}


def test_meta_cognition_reads_persisted_decisions(tmp_path, monkeypatch):
    import json

    from core import meta_cognition_engine as meta

    state_file = tmp_path / "cognition_state.json"
    state_file.write_text(json.dumps({
        "cumulative_decisions": 12,
        "average_quality": 0.81,
        "quality_trend": "improving",
    }), encoding="utf-8")
    monkeypatch.setattr(meta, "COGNITION_STATE_FILE", state_file)
    engine = meta.MetaCognitionEngine()
    assert engine.get_decision_quality_trend() == {
        "total_decisions_evaluated": 12,
        "recent_average": 0.81,
        "trend": "improving",
    }
    assert engine.get_recent_biases() == []


def test_optional_factory_call_uses_parameter_semantics_without_guessing():
    from core.ai_self_upgrade_engine import _invoke_optional_factory as compat
    from core.engine_initializer import _invoke_optional_factory

    calls = []

    def singleton():
        calls.append(("singleton",))
        return "single"

    def with_path(project_root):
        calls.append(("path", project_root))
        return "path"

    def with_threshold(cache_size=10):
        calls.append(("threshold", cache_size))
        return "threshold"

    assert _invoke_optional_factory(singleton, "P") == "single"
    assert _invoke_optional_factory(with_path, "P") == "path"
    assert _invoke_optional_factory(with_threshold, "P") == "threshold"
    assert compat is _invoke_optional_factory
    assert calls == [("singleton",), ("path", "P"), ("threshold", 10)]


def test_meta_cognition_without_decisions_keeps_zero_trend(tmp_path, monkeypatch):
    from core import meta_cognition_engine as meta

    monkeypatch.setattr(meta, "COGNITION_STATE_FILE", tmp_path / "missing.json")
    assert meta.MetaCognitionEngine().get_decision_quality_trend() == {
        "total_decisions_evaluated": 0,
        "recent_average": 0.0,
        "trend": "stable",
    }
