"""Task 9：六阶段启动装配、能力诊断与控制器关闭契约。"""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from core.engine_initializer import (
    AssemblyPhase,
    StartupAssembly,
    StartupStep,
)

CONTROLLER = Path(__file__).resolve().parent.parent / "core" / "ai_controller.py"


class _ShutdownTarget:
    def __init__(self, events: list[str]):
        self.events = events

    def shutdown(self):
        self.events.append("resource")

    def unsubscribe(self, name: str):
        self.events.append(f"unsub:{name}")

    def unregister_subscriber(self, name: str):
        self.events.append(f"uss:{name}")


class _EventProbe:
    def __init__(self, events: list[str]):
        self.events = events

    def unsubscribe(self, event_name: str, callback):
        self.events.append(f"event:{event_name}:{callback.__name__}")


def _shutdown_probe_host(events: list[str]):
    from core.ai_controller import AIController

    target = _ShutdownTarget(events)
    event_bus = _EventProbe(events)
    host: Any = AIController.__new__(AIController)
    host._startup_assembly = StartupAssembly()
    host._startup_closed = False
    host._startup_shutdown_report = None
    host.interruption_handler = SimpleNamespace(stop_listening=lambda: events.append("listener"))
    host._portrait_thread = SimpleNamespace(is_alive=lambda: False, join=lambda timeout: None)
    host.project_state = target
    host.event_bus = event_bus
    host._on_chapter_generated_event = lambda **kwargs: None
    host._startup_resources = [("resource", target)]
    host._startup_subscriptions = [
        ("psm", target, "unsubscribe"),
        ("uss", target, "unregister_subscriber"),
        ("event:chapter.generated", (event_bus, "chapter.generated", host._on_chapter_generated_event), "unsubscribe_event"),
    ]
    return host


def _step(name: str, *, optional: bool = False, requires=()):
    return StartupStep(
        key=name,
        description=name,
        requires=tuple(requires),
        optional=optional,
        action=lambda: None,
        capability_attr=name,
    )


def test_phase_order_and_required_dependency_gate():
    assembly = StartupAssembly()
    assembly.register_phase(AssemblyPhase.BASIC, [_step("paths")])
    assembly.register_phase(AssemblyPhase.STATE, [
        _step("world", requires=("paths",)), _step("task_planner"),
    ])
    assembly.register_phase(AssemblyPhase.PERSISTENCE, [_step("psm", requires=("task_planner",))])
    assembly.register_phase(AssemblyPhase.DOMAIN, [_step("outline", requires=("world",))])
    assembly.register_phase(AssemblyPhase.ENHANCEMENT, [_step("quality", optional=True)])
    assembly.register_phase(AssemblyPhase.PERIPHERAL, [_step("events")])

    report = assembly.run()
    assert [phase["phase"] for phase in report["phases"]] == [
        "basic", "state", "persistence", "domain", "enhancement", "peripheral",
    ]
    assert all(phase["reached"] is True for phase in report["phases"])
    assert all(phase["status"] == "initialized" for phase in report["phases"])
    assert all(step["status"] == "initialized" for step in report["steps"].values())


def test_missing_required_dependency_blocks_consumer_but_not_independent_optional():
    assembly = StartupAssembly()
    assembly.register_phase(AssemblyPhase.STATE, [_step("world")])
    assembly.register_phase(
        AssemblyPhase.DOMAIN,
        [_step("outline", requires=("missing",)), _step("quality", optional=True)],
    )

    report = assembly.run()
    outline = report["steps"]["outline"]
    quality = report["steps"]["quality"]
    assert outline["status"] == "blocked"
    assert "missing" in outline["degraded_reason"]
    assert quality["status"] == "initialized"
    assert report["ready"] is False


def test_optional_failure_records_module_and_degradation_without_raising():
    def broken():
        message = "engine unavailable"
        raise RuntimeError(message)

    assembly = StartupAssembly()
    assembly.register_phase(AssemblyPhase.ENHANCEMENT, [
        StartupStep(
            key="quality", description="quality", optional=True,
            module="core.quality_engine", factory="QualityEngine",
            action=broken, capability_attr="quality",
        ),
    ])
    report = assembly.run()
    capability = report["steps"]["quality"]
    assert capability["status"] == "degraded"
    assert capability["enabled"] is False
    assert capability["module"] == "core.quality_engine"
    assert capability["implementation"] == "core.quality_engine.QualityEngine"
    assert "engine unavailable" in capability["degraded_reason"]
    assert capability["close_order"] is None


def _controller_init_node() -> ast.FunctionDef | ast.AsyncFunctionDef:
    tree = ast.parse(CONTROLLER.read_text(encoding="utf-8"))
    cls = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and node.name == "AIController"
    )
    return next(
        node for node in cls.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__init__"
    )


def _phase_call(node: ast.AST) -> tuple[int, str] | None:
    if not isinstance(node, ast.Call):
        return None
    if not isinstance(node.func, ast.Attribute) or node.func.attr != "_startup_phase":
        return None
    if not node.args or not isinstance(node.args[0], ast.Constant):
        return None
    phase = node.args[0].value
    if not isinstance(phase, str):
        return None
    return node.lineno, phase


def test_controller_declares_phase_boundaries_in_original_order():
    init = _controller_init_node()
    phase_calls = [item for node in ast.walk(init) if (item := _phase_call(node))]
    phases = [name for _, name in sorted(phase_calls)]
    assert phases == ["basic", "state", "persistence", "domain", "enhancement", "peripheral"]
    assert len(phase_calls) == 6


def test_controller_startup_report_requires_real_constructor(monkeypatch):
    from core.ai_controller import AIController

    host: Any = AIController.__new__(AIController)
    host._startup_assembly = StartupAssembly()
    host._startup_resources = []
    host._startup_subscriptions = []
    host._startup_shutdown_report = None
    host.project_root = "."
    report = AIController.get_startup_assembly_report(host)
    assert len(report["phases"]) == 6
    assert all(phase["reached"] is False for phase in report["phases"])
    assert all(phase["status"] == "not_reached" for phase in report["phases"])
    assert report["steps"]["project_root"]["enabled"] is True
    assert report["steps"]["chapter_generator"]["enabled"] is False
    assert report["shutdown"]["status"] == "not_started"
    assert report["ready"] is False
    assert "chapter_generator" not in report["missing_required"]
    assert "world_state" in report["missing_required"]


def test_real_writing_service_constructs_without_optional_quality_inspector():
    from core.chapter_generator import ChapterGenerator

    generator = ChapterGenerator(log_callback=None, model_client=None, quality_inspector=None)
    assert isinstance(generator, ChapterGenerator)
    assert generator.quality_inspector is None


def test_controller_report_marks_dummy_core_component_degraded():
    from core.ai_controller import AIController
    from core.null_objects import DummyQualityInspector

    host: Any = AIController.__new__(AIController)
    host._startup_assembly = StartupAssembly()
    host._startup_resources = []
    host._startup_subscriptions = []
    host._startup_shutdown_report = None
    host.quality_inspector = DummyQualityInspector()
    capability = AIController.get_startup_assembly_report(host)["steps"]["quality_inspector"]
    assert capability["enabled"] is False
    assert capability["status"] == "degraded"
    assert "placeholder" in capability["degraded_reason"]


def test_controller_report_unifies_action_plugin_and_capability_registrations():
    from core.ai_controller import AIController

    host: Any = AIController.__new__(AIController)
    host._startup_assembly = StartupAssembly()
    host._startup_resources = []
    host._startup_subscriptions = []
    host._startup_shutdown_report = None
    host._action_registry = {"chat": (lambda: None, False), "write": (lambda: None, True)}
    host.plugin_manager = SimpleNamespace(get_status=lambda: {
        "manager_version": "test", "total_files": 2, "loaded": 1,
        "failed": ["broken.py"], "actions": ["chat"],
    })
    host.capability_registry = SimpleNamespace(list_capabilities=lambda: [
        SimpleNamespace(name="ai_controller"), SimpleNamespace(name="writing"),
    ])

    registrations = AIController.get_startup_assembly_report(host)["registrations"]
    assert registrations["actions"]["count"] == 2
    assert registrations["actions"]["names"] == ["chat", "write"]
    assert registrations["plugins"]["loaded"] == 1
    assert registrations["plugins"]["failed"] == ["broken.py"]
    assert registrations["capabilities"]["count"] == 2
    assert registrations["capabilities"]["names"] == ["ai_controller", "writing"]


def test_controller_shutdown_unsubscribes_and_stops_resources_once():
    from core.ai_controller import AIController

    events: list[str] = []
    host = _shutdown_probe_host(events)
    plan = AIController.get_startup_assembly_report(host)["close_plan"]
    assert plan == ["event:chapter.generated", "uss", "psm", "interruption_handler",
                    "self_portrait", "resource"]
    first = AIController.shutdown(host)
    second = AIController.shutdown(host)

    assert first == {
        "status": "stopped",
        "closed": ["event:chapter.generated", "uss", "psm", "interruption_handler", "resource"],
        "errors": [],
    }
    assert second == {"status": "already_stopped", "closed": [], "errors": []}
    assert events == [
        "event:chapter.generated:<lambda>", "uss:AIController",
        "unsub:AIController_compat", "listener", "resource",
    ]


def test_psm_legacy_subscription_registration_is_not_duplicated():
    from core.ai_controller import AIController

    class PSM:
        def __init__(self):
            self.callbacks = {}
            self.unsubscribed = []

        def subscribe(self, name, callback):
            self.callbacks[name] = callback

        def unsubscribe(self, name):
            self.unsubscribed.append(name)
            self.callbacks.pop(name, None)

    host: Any = AIController.__new__(AIController)
    psm = PSM()
    host.project_state = psm
    host._startup_subscriptions = []
    host._log = lambda *args, **kwargs: None
    host.__dict__["current_project_id"] = None
    host.__dict__["current_task_id"] = None
    host.__dict__["current_task_status"] = "none"
    host.__dict__["creation_allowed"] = False
    AIController._psm_subscribe_legacy_sync(host)
    AIController._psm_subscribe_legacy_sync(host)
    assert list(psm.callbacks) == ["AIController_compat"]
    assert [item[0] for item in host._startup_subscriptions] == ["psm:AIController_compat"]
    host._startup_resources = []
    host.interruption_handler = None
    host._portrait_thread = None
    host._startup_closed = False
    host._startup_shutdown_report = None
    result = AIController.shutdown(host)
    assert result["errors"] == []
    assert psm.unsubscribed == ["AIController_compat"]


def test_main_and_gui_click_close_through_controller_shutdown():
    root = Path(__file__).resolve().parent.parent
    main_source = (root / "main.py").read_text(encoding="utf-8")
    gui_source = (root / "core" / "gui.py").read_text(encoding="utf-8")
    main_close = main_source.split("def on_closing():", 1)[1].split("root.protocol", 1)[0]
    gui_close = gui_source.split("def on_closing(self):", 1)[1].split("def _save_all_state", 1)[0]
    assert ".shutdown()" in main_close
    assert ".shutdown()" in gui_close
    assert "already_stopped" not in main_close


def test_gui_constructor_keeps_signature_and_explicit_display_smoke_status(monkeypatch):
    import inspect
    import tkinter as tk

    import core.gui as gui_module
    from core.gui import CompleteAssistantGUI

    signature = inspect.signature(CompleteAssistantGUI.__init__)
    assert list(signature.parameters) == ["self", "root", "startup_result", "project_id"]
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"GUI not displayed in this environment: {exc}")
    root.withdraw()

    class Controller:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.topic_manager = None
            self.current_topic = "default"

        def shutdown(self):
            return {"status": "stopped", "closed": [], "errors": []}

    monkeypatch.setattr(gui_module, "AIController", Controller)
    monkeypatch.setattr(gui_module, "MacroRecorder", lambda **kwargs: object())
    monkeypatch.setattr(gui_module, "PluginManager", lambda **kwargs: object())
    try:
        app = CompleteAssistantGUI(root, startup_result=None, project_id="p-smoke")
        assert app.startup_complete is True
        assert app.ai_controller.kwargs["project_id"] == "p-smoke"
        assert callable(app.on_closing)
    finally:
        root.destroy()


def test_event_bus_reinitialization_does_not_duplicate_subscriptions(monkeypatch):
    from core import enhanced_event_bus as ebus
    from core.ai_controller import AIController

    class Bus:
        def __init__(self):
            self.subscriptions: dict[str, list] = {}
            self.unsubscribed: list[tuple[str, str]] = []

        def publish(self, *args, **kwargs):
            return None

        def subscribe(self, event_name, callback, **kwargs):
            self.subscriptions.setdefault(event_name, []).append(callback)

        def unsubscribe(self, event_name, callback):
            self.unsubscribed.append((event_name, callback.__name__))
            self.subscriptions[event_name].remove(callback)

        def reset_log(self):
            self.unsubscribed.clear()

    bus = Bus()
    monkeypatch.setattr(ebus, "get_enhanced_event_bus", lambda: bus)
    host: Any = AIController.__new__(AIController)
    host.project_id = None
    host.event_bus = None
    host._log = lambda *args, **kwargs: None
    host._startup_resources = []
    host._startup_subscriptions = []
    host._init_cross_module_coordinator = lambda: None
    host._init_capability_registry = lambda: None
    AIController._init_enhanced_event_bus(host)
    AIController._init_enhanced_event_bus(host)
    assert all(len(items) == 1 for items in bus.subscriptions.values())
    assert len(host._startup_subscriptions) == 3
    bus.reset_log()  # 只统计 shutdown 退订；重初始化去重已在上面断言。
    host.interruption_handler = None
    host._portrait_thread = None
    host._startup_closed = False
    host._startup_shutdown_report = None
    assert bus.unsubscribed == []
    report = AIController.shutdown(host)
    assert report["errors"] == []
    assert [name for name, _ in bus.unsubscribed] == [
        "learning.experience_added", "quality.inspected", "chapter.generated",
    ]
