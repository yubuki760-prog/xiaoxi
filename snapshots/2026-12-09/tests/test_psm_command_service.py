"""Task 6：PSM 命令、版本、幂等与旧写路径适配回归。"""
from __future__ import annotations

import json
from types import MethodType, SimpleNamespace
from typing import Any

import pytest

from core import project_state_manager as psm_module
from core.ai_controller import AIController
from core.project_state_manager import (
    ProjectStateManager,
    ProjectStatus,
    RecoveryPrivilege,
    TransitionCommand,
)
from core.state_manager import StateManager


@pytest.fixture
def manager(tmp_path, monkeypatch):
    ProjectStateManager.reset_instance_for_test()
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy")
    instance = ProjectStateManager()
    instance.initialize()
    monkeypatch.setattr(instance, "_sync_to_state_bus_locked", lambda: None)
    instance.set_project_info(
        project_id="p-command",
        task_id="t-command",
        project_dir=str(tmp_path),
        source="test_setup",
    )
    yield instance
    ProjectStateManager.reset_instance_for_test()


def _advance_to_generated(manager: ProjectStateManager) -> None:
    for target in (
        ProjectStatus.PLANNING,
        ProjectStatus.SPEC_CONFIRMED,
        ProjectStatus.OUTLINE_GENERATING,
        ProjectStatus.OUTLINE_GENERATED,
    ):
        result = manager.transition(
            TransitionCommand(target_status=target, source="test_setup")
        )
        assert result.code == "OK", result.message


def _controller(manager: ProjectStateManager) -> Any:
    host = SimpleNamespace(
        project_state=manager,
        _state_lock=__import__("threading").RLock(),
        current_task_status="none",
        creation_allowed=False,
        logs=[],
    )
    host._log = lambda message, level="INFO": host.logs.append((message, level))
    host._set_task_status = MethodType(AIController._set_task_status, host)
    host._set_creation_allowed = MethodType(AIController._set_creation_allowed, host)
    host._restore_status_privileged = MethodType(
        AIController._restore_status_privileged, host
    )

    def sync(old, new):
        del old
        host.current_task_status = new.status.to_legacy()
        host.creation_allowed = new.creation_allowed

    manager.subscribe("controller_test_view", sync)
    return host


def test_transition_command_returns_revision_and_persists_schema(manager, tmp_path):
    before = manager.snapshot()
    assert before.schema_version == 1
    assert before.revision >= 1

    result = manager.transition(
        TransitionCommand(
            target_status=ProjectStatus.PLANNING,
            expected_revision=before.revision,
            command_id="cmd-planning-1",
            source="test",
        )
    )

    assert result.code == "OK"
    assert result.status == ProjectStatus.PLANNING
    assert result.revision == before.revision + 1
    disk = json.loads((tmp_path / "system" / "project_state.json").read_text(encoding="utf-8"))
    assert disk["schema_version"] == 1
    assert disk["revision"] == result.revision
    assert disk["last_command_id"] == "cmd-planning-1"


def test_expected_revision_conflict_does_not_write_or_notify(manager):
    events = []
    manager.subscribe("cas", lambda old, new: events.append((old.status, new.status)))
    result = manager.transition(
        TransitionCommand(
            target_status=ProjectStatus.PLANNING,
            expected_revision=manager.snapshot().revision + 100,
            source="test",
        )
    )
    assert result.code == "REVISION_CONFLICT"
    assert manager.get_status() == ProjectStatus.NONE
    assert events == []


def test_duplicate_command_id_and_same_status_are_noop(manager):
    command = TransitionCommand(
        target_status=ProjectStatus.PLANNING,
        command_id="same-command",
        source="test",
    )
    first = manager.transition(command)
    revision = manager.snapshot().revision
    events = []
    manager.subscribe("dup", lambda old, new: events.append((old, new)))

    replay = manager.transition(command)
    same_value = manager.transition(
        TransitionCommand(target_status=ProjectStatus.PLANNING, source="test")
    )

    assert first.code == "OK"
    assert replay.code == "NOOP"
    assert same_value.code == "NOOP"
    assert replay.revision == revision
    assert same_value.revision == revision
    assert manager.snapshot().revision == revision
    assert len(manager.get_state().status_history) == 1
    assert events == []


def test_illegal_command_leaves_state_and_history_unchanged(manager):
    before = manager.snapshot()
    result = manager.transition(
        TransitionCommand(target_status=ProjectStatus.COMPLETED, source="test")
    )
    assert result.code == "ILLEGAL_TRANSITION"
    assert manager.snapshot().status == ProjectStatus.NONE
    assert manager.snapshot().revision == before.revision
    assert len(manager.get_state().status_history) == 0


def test_force_recover_requires_audit_and_records_privilege(manager):
    missing = manager.transition(
        TransitionCommand(
            target_status=ProjectStatus.IN_PROGRESS,
            force=True,
            source="recovery_test",
        )
    )
    assert missing.code == "PRIVILEGE_REQUIRED"
    assert manager.get_status() == ProjectStatus.NONE

    result = manager.transition(
        TransitionCommand(
            target_status=ProjectStatus.IN_PROGRESS,
            force=True,
            source="recovery_test",
            reason="verified restart recovery",
            recovery_id="recovery-001",
            privilege=RecoveryPrivilege.EXPLICIT_FORCE,
        )
    )
    assert result.code == "OK"
    entry = manager.get_state().status_history[-1]
    assert entry["privileged"] is True
    assert entry["recovery_id"] == "recovery-001"
    assert entry["command_id"]


def test_progress_event_old_snapshot_is_before_change(manager):
    events = []
    manager.subscribe(
        "old-state", lambda old, new: events.append((old.completed_chapters, new.completed_chapters))
    )
    manager.set_progress(completed_chapters=3, current_chapter=3, source="test")
    manager.set_progress(completed_chapters=4, current_chapter=4, source="test")
    assert events == [(0, 3), (3, 4)]


def test_set_progress_distinguishes_explicit_zero(manager):
    manager.set_progress(completed_chapters=4, current_chapter=4, total_chapters=40)
    manager.set_progress(completed_chapters=0, current_chapter=0, total_chapters=0)
    state = manager.get_state()
    assert state.completed_chapters == 0
    assert state.current_chapter == 0
    assert state.total_chapters == 0


def test_clear_project_identity_is_explicit_and_not_treated_as_omitted(manager):
    project_dir = manager.get_state().project_dir
    manager.set_project_info(project_id="", clear_project_id=True, source="test_close")
    assert manager.get_project_id() is None
    assert manager.get_state().project_dir == project_dir


def test_state_manager_outline_update_delegates_to_psm(tmp_path, monkeypatch):
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy")
    psm = ProjectStateManager()
    psm.initialize()
    monkeypatch.setattr(psm, "_sync_to_state_bus_locked", lambda: None)
    psm.set_project_info(project_id="p-outline", project_dir=str(tmp_path), source="test")
    _advance_to_generated(psm)
    legacy = StateManager()

    assert legacy.update_project_state(
        "p-outline", outline_confirmed=True, project_state=psm
    )
    assert psm.get_state().outline_confirmed is True
    assert psm.get_status() == ProjectStatus.OUTLINE_CONFIRMED



class _RecordingPSM:
    def __init__(self, project_id="p-one", task_id="t-one"):
        self.project_id = project_id
        self.task_id = task_id
        self.calls = []

    def get_project_id(self):
        return self.project_id

    def get_task_id(self):
        return self.task_id

    def set_outline_confirmed(self, value, source=""):
        self.calls.append(("outline_confirmed", value))
        return True

    def set_outline_exists(self, value, source=""):
        self.calls.append(("outline_exists", value))

    def set_creation_allowed(self, value, source=""):
        self.calls.append(("creation_allowed", value))

    def set_progress(self, **kwargs):
        self.calls.append(("progress", kwargs))

    def set_project_info(self, **kwargs):
        self.calls.append(("project_info", kwargs))

    def transition(self, command):
        self.calls.append(("status", command.target_status))
        return SimpleNamespace(ok=True)


def test_update_project_state_rejects_cross_project_before_mutation():
    psm = _RecordingPSM(project_id="p-other")
    legacy = StateManager()
    assert legacy.update_project_state("p-one", status="planned", project_state=psm) is False
    assert psm.calls == []


def test_update_project_state_routes_all_lifecycle_fields():
    psm = _RecordingPSM()
    legacy = StateManager()
    assert legacy.update_project_state(
        "p-one",
        outline_confirmed=True,
        outline_exists=True,
        creation_allowed=False,
        completed_chapters=3,
        current_chapter=4,
        total_chapters=40,
        total_volumes=2,
        current_volume=1,
        task_id="t-one",
        status="planned",
        project_state=psm,
    ) is True
    names = [name for name, _ in psm.calls]
    assert names == [
        "outline_confirmed", "outline_exists", "creation_allowed",
        "progress", "project_info", "status",
    ]
    assert psm.calls[3][1]["completed_chapters"] == 3
    assert psm.calls[3][1]["current_chapter"] == 4


def test_update_project_state_without_psm_preserves_legacy_fields(tmp_path, monkeypatch):
    from core import state_manager as state_module

    monkeypatch.setattr(state_module, "TASK_TRACKING_DIR", str(tmp_path))
    legacy = StateManager()
    monkeypatch.setattr(legacy, "save_state_version", lambda *args: True)
    assert legacy.update_project_state(
        "p-legacy", outline_confirmed=True, custom_field="kept",
    ) is True
    state_file = tmp_path / "project_states" / "project_p-legacy.json"
    data = json.loads(state_file.read_text(encoding="utf-8"))
    assert data["outline_confirmed"] is True
    assert data["custom_field"] == "kept"

def test_controller_setters_delegate_and_reject_illegal_status(manager):
    host = _controller(manager)
    host._set_task_status("planned")
    assert manager.get_status() == ProjectStatus.PLANNING
    assert host.current_task_status == "planned"

    host._set_task_status("completed")
    assert manager.get_status() == ProjectStatus.PLANNING
    assert any("ILLEGAL_TRANSITION" in message for message, _ in host.logs)

    host._set_creation_allowed(False, "test block")
    assert manager.get_state().creation_allowed is False
    assert host.creation_allowed is False


def test_task_planner_adapter_updates_plan_and_psm_once(manager):
    from core.task_planner import TaskPlanner

    planner = TaskPlanner(project_dir=manager.get_project_dir())
    planner.update_plan("t-command", {"task_id": "t-command", "status": "planned"})
    syncs = []
    manager.set_task_planner_sync(lambda task_id, status: syncs.append((task_id, status)))

    result = manager.transition(
        TransitionCommand(target_status=ProjectStatus.PLANNING, source="test")
    )
    assert result.code == "OK"
    assert syncs == [("t-command", "planned")]


def test_task_planner_lifecycle_entry_routes_through_psm(manager):
    from core.task_planner import TaskPlanner

    planner = TaskPlanner(project_dir=manager.get_project_dir())
    planner.set_project_state(manager)
    planner._save_plan({"task_id": "t-command", "project_id": "p-command"})
    planner.update_plan_status("t-command", "planned")
    assert manager.get_status() == ProjectStatus.PLANNING
    assert planner.get_plan("t-command")["status"] == "planned"

    planner.update_plan_status("t-command", "completed")
    assert manager.get_status() == ProjectStatus.PLANNING
    assert planner.get_plan("t-command")["status"] == "planned"


def test_psm_planner_projection_saves_once_without_recursion(manager, monkeypatch):
    from core.task_planner import TaskPlanner

    planner = TaskPlanner(project_dir=manager.get_project_dir())
    planner.set_project_state(manager)
    planner._save_plan({"task_id": "t-command", "project_id": "p-command"})
    save_calls = []
    original_save = planner._save_plan

    def counting_save(plan):
        save_calls.append(plan.get("status"))
        original_save(plan)

    monkeypatch.setattr(planner, "_save_plan", counting_save)
    manager.set_task_planner_sync(planner.update_plan_status)
    planner.update_plan_status("t-command", "planned")

    assert manager.get_status() == ProjectStatus.PLANNING
    assert save_calls == ["planned"]
    assert planner.get_plan("t-command")["status"] == "planned"


def test_state_manager_psm_routing_does_not_write_legacy_project_state(
    tmp_path, monkeypatch, manager
):
    legacy = StateManager()
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy")
    old_path = psm_module.STATE_STORAGE_DIR / "project_p-command.json"
    assert legacy.update_project_state(
        "t-command", outline_confirmed=False, project_state=manager
    )
    assert not old_path.exists()


def test_verified_outline_recovery_uses_lifecycle_without_privileged_jump(manager):
    host = _controller(manager)
    host.task_planner = SimpleNamespace(get_plan=lambda _task_id: {"status": "outline_generated"})
    host._recover_writing_from_outline = MethodType(
        AIController._recover_writing_from_outline, host
    )
    for status in (ProjectStatus.PLANNING, ProjectStatus.SPEC_CONFIRMED,
                   ProjectStatus.OUTLINE_GENERATING, ProjectStatus.OUTLINE_GENERATED):
        assert manager.transition_to(status, source="test")
    assert host._recover_writing_from_outline("t-command")
    assert manager.get_status() == ProjectStatus.IN_PROGRESS
    entry = manager.get_state().status_history[-1]
    assert "privileged" not in entry
    assert entry["from"] == "outline_confirmed"
    assert entry["to"] == "in_progress"
    assert entry["command_id"]


def test_uss_clear_none_propagates_to_psm(manager, monkeypatch):
    from core import unified_state_sync as uss_module

    callbacks = []

    class Bus:
        def register_subscriber(self, name, on_project_changed):
            del name
            callbacks.append(on_project_changed)

        def get_current_project_id(self):
            return None

        def set_current_project_id(self, value, source=""):
            del value, source

    monkeypatch.setattr(uss_module, "get_unified_state_sync", lambda: Bus())
    psm_module.inject_compat_layer_into_controller(object(), psm=manager)
    assert len(callbacks) == 1
    callbacks[0](None, "p-command")
    assert manager.get_project_id() is None


def _integrated_harness(manager):
    from core.task_planner import TaskPlanner

    planner = TaskPlanner(project_dir=manager.get_project_dir())
    planner.set_project_state(manager)
    planner._save_plan({"task_id": "t-command", "project_id": "p-command"})
    manager.set_task_planner_sync(planner.update_plan_status)
    host = _controller(manager)
    events = []
    manager.subscribe("integrated", lambda old, new: events.append((old.status, new.status)))
    return planner, host, events


def _controller_stage(manager, planner, host):
    del planner
    assert host._set_task_status("planned")
    return manager.snapshot().revision - 1


def _planner_replay_stage(manager, planner, host):
    assert host._set_task_status("planned")
    revision = manager.snapshot().revision
    planner.update_plan_status("t-command", "planned")
    return revision


def _recovery_stage(manager, planner, host):
    del planner
    assert host._set_task_status("planned")
    revision = manager.snapshot().revision
    assert host._restore_status_privileged("paused", "integrated-recovery")
    return revision


@pytest.mark.parametrize(
    ("action", "expected_status", "expected_plan", "event_count", "revision_delta", "recovery_id"),
    [
        (_controller_stage, ProjectStatus.PLANNING, "planned", 1, 1, ""),
        (_planner_replay_stage, ProjectStatus.PLANNING, "planned", 1, 0, ""),
        (_recovery_stage, ProjectStatus.PAUSED, "paused", 2, 1, "integrated-recovery"),
    ],
)
def test_controller_planner_and_recovery_share_one_psm_snapshot(
    manager, action, expected_status, expected_plan, event_count, revision_delta, recovery_id
):
    planner, host, events = _integrated_harness(manager)
    revision = action(manager, planner, host)
    assert manager.get_status() == expected_status
    assert planner.get_plan("t-command")["status"] == expected_plan
    assert len(events) == event_count
    assert manager.snapshot().revision == revision + revision_delta
    assert manager.get_state().status_history[-1].get("recovery_id", "") == recovery_id


def test_legacy_status_unknown_is_not_silently_accepted_by_command(manager):
    result = manager.transition(
        TransitionCommand(target_status="teleporting", source="test")
    )
    assert result.code == "CORRUPT_STATE"
    assert manager.get_status() == ProjectStatus.NONE
