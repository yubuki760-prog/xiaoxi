"""Task 7：USS/PSM 显式兼容属性、幂等订阅与禁止动态类替换。"""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from core import project_state_manager as psm_module
from core.project_state_manager import ProjectStateManager
from core.unified_state_sync import UnifiedStateSync

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def psm(tmp_path, monkeypatch):
    ProjectStateManager.reset_instance_for_test()
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy")
    manager = ProjectStateManager()
    manager.initialize()
    monkeypatch.setattr(manager, "_sync_to_state_bus_locked", lambda: None)
    manager.set_project_info(project_id="p-one", task_id="t-one", source="test")
    yield manager
    ProjectStateManager.reset_instance_for_test()


@pytest.fixture
def bus():
    instance = UnifiedStateSync()
    yield instance
    instance.shutdown()


def test_usss_controller_injection_does_not_replace_class_or_duplicate_subscription(bus):
    class Controller:
        pass

    controller = Controller()
    original = type(controller)
    bus.inject_into_ai_controller(controller)
    bus.inject_into_ai_controller(controller)

    assert type(controller) is original
    assert list(bus._subscribers).count("AIController") == 1
    assert "AIController" in bus.get_subscribers()
    assert len(bus.get_subscribers()) == 1


def test_controller_repeated_injection_uses_psm_not_stale_instance_cache(psm, bus):
    from core.ai_controller import AIController

    controller = AIController.__new__(AIController)
    controller.project_state = psm
    controller.__dict__["current_project_id"] = "stale-project"
    psm.set_project_info(project_id="p-authoritative", source="test")

    bus.inject_into_ai_controller(controller)
    bus.inject_into_ai_controller(controller)

    assert bus.get_current_project_id() == "p-authoritative"
    assert controller.current_project_id == "p-authoritative"
    assert list(bus._subscribers).count("AIController") == 1


def test_psm_compat_layer_does_not_replace_class_and_is_idempotent(psm, monkeypatch):
    class Controller:
        pass

    controller = Controller()
    original = type(controller)
    from core import unified_state_sync as uss_module

    class FakeBus:
        def __init__(self):
            self.callbacks = []

        def register_subscriber(self, name, on_project_changed):
            del name
            self.callbacks.append(on_project_changed)

        def get_current_project_id(self):
            return psm.get_project_id()

        def set_current_project_id(self, value, source=""):
            del value, source

    fake_bus = FakeBus()
    monkeypatch.setattr(uss_module, "get_unified_state_sync", lambda: fake_bus)
    assert psm_module.inject_compat_layer_into_controller(controller, psm=psm)
    assert psm_module.inject_compat_layer_into_controller(controller, psm=psm)
    assert type(controller) is original


def test_controller_explicit_properties_delegate_to_psm(psm):
    from core.ai_controller import AIController

    host: Any = SimpleNamespace(project_state=psm)
    assert AIController.current_project_id.fget(host) == "p-one"
    AIController.current_task_id.fset(host, "t-two")
    assert psm.get_task_id() == "t-two"

    AIController.current_task_status.fset(host, "planned")
    assert psm.get_status_legacy() == "planned"
    assert AIController.current_task_status.fget(host) == "planned"

    AIController.creation_allowed.fset(host, False)
    assert psm.get_state().creation_allowed is False
    assert AIController.creation_allowed.fget(host) is False


def _recovery_controller(psm):
    from core.ai_controller import AIController

    class RecoveryController(AIController):
        def _log(self, message: str, level: str = "INFO", *args: Any, **kwargs: Any) -> None:
            del message, level, args, kwargs

    controller = RecoveryController.__new__(RecoveryController)
    controller.project_state = psm
    return controller


def test_psm_recovery_does_not_overwrite_loaded_progress(psm):
    psm.set_progress(total_chapters=120, total_volumes=3, source="test")
    controller = _recovery_controller(psm)
    task = {
        "project_id": "p-one", "task_id": "t-one", "status": "in_progress",
        "total_chapters": 0, "total_volumes": 0,
    }

    controller._psm_apply_active_task(task)

    state = psm.get_state()
    assert state.total_chapters == 120
    assert state.total_volumes == 3


def test_psm_recovery_supplements_missing_progress_safely(psm):
    controller = _recovery_controller(psm)
    task = {
        "project_id": "p-one", "task_id": "t-one", "status": "in_progress",
        "total_chapters": "80", "total_volumes": "bad",
    }

    controller._psm_apply_active_task(task)

    state = psm.get_state()
    assert state.total_chapters == 80
    assert state.total_volumes == 0


class _StatusPersonality:
    def get_stats(self):
        return {"name": "筱溪"}


class _StatusProgress:
    def list_pending_tasks(self):
        return []


def test_full_system_status_normalizes_plugin_list():
    from core.ai_controller_system_status_mixin import AISystemStatusMixin

    class StatusController(AISystemStatusMixin):
        progress_tracker: Any
        personality: Any
        knowledge_manager: Any
        learning_engine: Any
        plugin_manager: Any
        backup_manager: Any
        permanent_memory: Any
        conversation_history: Any
        task_history: Any
        current_project_id: Any
        world_state: Any
        disk_cache: Any

        def _log(self, message: str, level: str = "INFO", *args: Any, **kwargs: Any) -> None:
            del message, level, args, kwargs

    controller = StatusController()
    controller.progress_tracker = _StatusProgress()
    controller.personality = _StatusPersonality()
    controller.knowledge_manager = None
    controller.learning_engine = None
    controller.plugin_manager = SimpleNamespace(get_plugin_list=lambda: [
        {"name": "a", "status": "active"},
        {"name": "b", "status": "failed"},
    ])
    controller.backup_manager = None
    controller.permanent_memory = None
    controller.conversation_history = []
    controller.task_history = []
    controller.current_project_id = "p-one"
    controller.world_state = None
    controller.disk_cache = None

    status = controller.get_full_system_status()

    assert status["plugins"]["total_plugins"] == 2
    assert status["plugins"]["active_plugins"] == 1
    assert status["plugins"]["failed_plugins"] == 1


def test_controller_properties_without_psm_use_instance_dict():
    from core.ai_controller import AIController

    host: Any = SimpleNamespace(__dict__={})
    AIController.current_project_id.fset(host, "legacy-p")
    AIController.current_task_id.fset(host, "legacy-t")
    AIController.current_task_status.fset(host, "planned")
    AIController.creation_allowed.fset(host, True)
    assert host.__dict__["current_project_id"] == "legacy-p"
    assert host.__dict__["current_task_id"] == "legacy-t"
    assert host.__dict__["current_task_status"] == "planned"
    assert host.__dict__["creation_allowed"] is True


def test_uss_project_change_updates_registered_views_once(bus):
    class View:
        current_project_id = None

    view = View()
    bus.inject_into_state_manager(view)
    bus.inject_into_state_manager(view)
    bus.set_current_project_id("p-two", source="test")
    bus.set_current_project_id("p-two", source="test")
    assert view.current_project_id == "p-two"
    assert list(bus._subscribers).count("StateManager") == 1


def test_same_value_psm_uss_roundtrip_has_no_event_or_revision_growth(psm, bus, monkeypatch):
    monkeypatch.setattr(psm, "_sync_to_state_bus_locked", lambda: None)
    changes = []
    bus.register_subscriber(
        name="roundtrip", on_project_changed=lambda new, old: changes.append((old, new))
    )
    for value in ("p-one", "p-one", "p-one"):
        bus.set_current_project_id(value, source="test")
    revision = psm.snapshot().revision
    psm._sync_to_state_bus_locked()
    assert bus.get_current_project_id() == "p-one"
    assert len(changes) == 1
    assert psm.snapshot().revision == revision


def test_real_bus_psm_roundtrip_is_idempotent(psm, bus, monkeypatch):
    from core import unified_state_sync as uss_module

    monkeypatch.setattr(uss_module, "get_unified_state_sync", lambda: bus)
    assert psm_module.inject_compat_layer_into_controller(SimpleNamespace(), psm=psm)
    assert psm_module.inject_compat_layer_into_controller(SimpleNamespace(), psm=psm)
    assert list(bus._subscribers).count("ProjectStateManager") == 1
    revision = psm.snapshot().revision
    bus.set_current_project_id("p-one", source="test_same")
    bus.set_current_project_id("p-two", source="test_switch")
    assert psm.get_project_id() == "p-two"
    assert bus.get_current_project_id() == "p-two"
    assert psm.snapshot().revision == revision + 1
    bus.set_current_project_id(None, source="test_clear")
    assert psm.get_project_id() is None
    assert psm.snapshot().revision == revision + 2


def test_world_and_state_views_read_narrow_project_provider():
    from core.state_manager import StateManager
    from core.world_state_manager import WorldStateManager

    for view_type in (WorldStateManager, StateManager):
        view = view_type.__new__(view_type)
        UnifiedStateSync.attach_project_id_provider(view, lambda: "p-authoritative")
        assert view.current_project_id == "p-authoritative"
        view.current_project_id = "p-local-cache"
        assert view.current_project_id == "p-authoritative"
        assert view.__dict__["current_project_id"] == "p-local-cache"


def test_world_project_switch_publishes_without_runtime_method_patch(bus, tmp_path):
    import threading

    from core.world_state_manager import WorldStateManager

    class _WorldView(WorldStateManager):
        def _log(self, msg, level="INFO"):
            del msg, level

        def _record_transaction(
            self, field: str, old_value: Any, new_value: Any,
            source: str = "unknown", chapter_num: int = 0,
        ):
            del field, old_value, new_value, source, chapter_num

    wsm = _WorldView.__new__(_WorldView)
    wsm.state_dir = str(tmp_path)
    wsm.current_world_id = "_main"
    wsm._lock = threading.RLock()
    wsm.setting_priority_cache = {}
    original_type = type(wsm)
    changes = []
    bus.register_subscriber(
        name="observer", on_project_changed=lambda new, old: changes.append((old, new))
    )

    bus.inject_into_world_state_manager(wsm)
    bus.inject_into_world_state_manager(wsm)
    wsm.set_current_project("p-two")

    assert type(wsm) is original_type
    assert "set_current_project" not in wsm.__dict__
    assert bus.get_current_project_id() == "p-two"
    assert changes == [(None, "p-two")]
    assert list(bus._subscribers).count("WorldStateManager") == 1


def test_state_property_write_publishes_through_explicit_port(bus):
    from core.state_manager import StateManager

    sm = StateManager.__new__(StateManager)
    bus.inject_into_state_manager(sm)
    sm.current_project_id = "p-two"
    sm.current_project_id = "p-two"

    assert bus.get_current_project_id() == "p-two"
    assert sm.current_project_id == "p-two"
    assert list(bus._subscribers).count("StateManager") == 1


def test_inject_all_attaches_narrow_provider_to_every_peripheral(bus):
    class Component:
        current_project_id = None

    components = {
        name: Component()
        for name in (
            "world_state_manager", "reconciliation_engine",
            "reasoning_engine", "state_manager",
        )
    }
    controller = Component()
    controller.current_project_id = None
    bus.inject_all(
        **components,
        ai_controller=controller,
        project_id_provider=lambda: "p-shared",
    )

    for component in components.values():
        assert UnifiedStateSync.get_component_project_id(component) == "p-shared"
    assert list(bus._subscribers).count("AIController") == 1


def test_architecture_checker_detects_new_runtime_class_patch(tmp_path):
    tools = ROOT / "tools" / "arch_health"
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location(
        "arch_health_contract_task7", tools / "architecture_contract.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    source = tmp_path / "core" / "new_state_patch.py"
    source.parent.mkdir()
    source.write_text(
        "def inject(obj):\n    obj.__class__ = type('Patched', (type(obj),), {})\n",
        encoding="utf-8",
    )
    findings = module.find_runtime_class_patches(tmp_path)
    assert [(item["source"], item["line"]) for item in findings] == [
        ("core/new_state_patch.py", 2)
    ]


def _class_patch_lines(relative: str) -> list[str]:
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    functions = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    assignments = [
        child for function in functions for child in ast.walk(function)
        if isinstance(child, ast.Assign)
    ]
    return [
        f"{relative}:{child.lineno}"
        for child in assignments
        for target in child.targets
        if isinstance(target, ast.Attribute) and target.attr == "__class__"
    ]


def test_source_has_no_runtime_class_patch_for_state_sync():
    files = (
        "core/unified_state_sync.py",
        "core/project_state_manager.py",
        "core/ai_controller.py",
        "core/world_state_manager.py",
        "core/state_manager.py",
    )
    offenders = [line for relative in files for line in _class_patch_lines(relative)]
    assert offenders == []
