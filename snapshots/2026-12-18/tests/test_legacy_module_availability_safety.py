"""Optional-module probing must isolate import and factory failures."""

from __future__ import annotations

import sys
import types

from core.module_availability_detector import ModuleAvailabilityDetector, OptionalModule


def _register(monkeypatch, name: str, module_path: str, factory_name: str = ""):
    info = OptionalModule(module_path=module_path, factory_name=factory_name)
    monkeypatch.setitem(ModuleAvailabilityDetector._modules, name, info)
    return info


def test_runtime_error_during_import_marks_only_that_module_unavailable(monkeypatch):
    _register(monkeypatch, "broken_optional", "broken_optional_module")

    def broken_import(_name):
        message = "optional initializer exploded"
        raise RuntimeError(message)

    monkeypatch.setattr("importlib.import_module", broken_import)

    assert ModuleAvailabilityDetector.is_available("broken_optional") is False
    assert ModuleAvailabilityDetector.get_module("broken_optional") is None
    assert ModuleAvailabilityDetector.get_all_status()["broken_optional"] is False


def test_factory_exception_does_not_cache_none_or_mark_module_unavailable(monkeypatch):
    calls = 0

    def factory():
        nonlocal calls
        calls += 1
        message = "factory unavailable"
        raise RuntimeError(message)

    module = types.SimpleNamespace(build=factory)
    monkeypatch.setattr(
        "importlib.import_module", lambda _name: module
    )
    try:
        info = _register(
            monkeypatch, "factory_optional", "factory_optional_module", "build"
        )

        assert ModuleAvailabilityDetector.get_instance("factory_optional") is None
        assert ModuleAvailabilityDetector.is_available("factory_optional") is True
        assert info._instance is None
        assert calls == 1
    finally:
        sys.modules.pop("factory_optional_module", None)


def test_status_survives_registration_during_probe(monkeypatch):
    _register(monkeypatch, "early_optional", "early_module")

    def import_and_register(module_path):
        if module_path == "early_module":
            late = OptionalModule(module_path="late_module")
            ModuleAvailabilityDetector.register_module(late)
        return types.SimpleNamespace()

    monkeypatch.setattr("importlib.import_module", import_and_register)

    try:
        status = ModuleAvailabilityDetector.get_all_status()
        assert status["early_optional"] is True
        assert "late_module" not in status
    finally:
        ModuleAvailabilityDetector._modules.pop("late_module", None)


def test_registration_replaces_previous_probe_state(monkeypatch):
    old = _register(monkeypatch, "replaceable", "old_module")
    old._available = True
    old._module = object()

    replacement = OptionalModule(module_path="replaceable")
    imported = types.ModuleType("replaceable")
    monkeypatch.setattr("importlib.import_module", lambda _name: imported)
    ModuleAvailabilityDetector.register_module(replacement)

    assert ModuleAvailabilityDetector._modules["replaceable"] is replacement
    assert ModuleAvailabilityDetector.get_module("replaceable") is imported
