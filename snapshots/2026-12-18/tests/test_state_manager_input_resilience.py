"""P382: 状态管理器拒绝危险任务ID、坏版本与不可序列化状态。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import core.state_manager as module
from core.state_manager import StateManager


@pytest.fixture
def manager(tmp_path: Path, monkeypatch: Any):
    task_dir = tmp_path / "tasks"
    task_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(module, "TASK_TRACKING_DIR", str(task_dir))
    instance = StateManager.__new__(StateManager)
    instance.atomic_operation_enabled = True
    instance.version_dir = str(tmp_path / "versions")
    monkeypatch.setattr(instance, "_log", lambda msg, level="INFO": None)
    return instance


@pytest.mark.parametrize("task_id", [None, "", "../escape", "a/b", "a\\b", "a\x00b", "."])
def test_unsafe_task_ids_are_rejected(manager: StateManager, task_id: Any) -> None:
    assert manager.save_state_init(task_id, {"x": 1}) is False
    assert manager.load_state_init(task_id) == {}
    assert manager.save_world_init(task_id, {}) is False
    assert manager.save_conflict(task_id, {}) is False


def test_valid_init_state_round_trip(manager: StateManager) -> None:
    assert manager.save_state_init("task_1", {"chapter": 2}) is True
    assert manager.load_state_init("task_1") == {"chapter": 2}
    assert manager.save_world_init("task_1", {"world": "城"}) is True
    assert manager.load_world_init("task_1") == {"world": "城"}
    assert manager.save_conflict("task_1", {"conflict": "对峙"}) is True
    assert manager.load_conflict("task_1") == {"conflict": "对峙"}


def test_non_mapping_or_unserializable_states_return_false(manager: StateManager) -> None:
    assert manager.save_state_init("task_1", None) is False
    assert manager.save_state_init("task_1", {"bad": object()}) is False
    assert manager.save_world_init("task_1", []) is False
    assert manager.save_conflict("task_1", "bad") is False


def test_bad_version_numbers_and_state_types_do_not_escape(manager: StateManager) -> None:
    assert manager.load_state_version("state", "task", None) is None
    assert manager.load_state_version("../state", "../task", "bad") is None
    assert manager.list_state_versions(None, "../task") == []
    assert manager.rollback_to_version("../task", "state", None) is False


def test_project_state_update_rejects_empty_id_and_bad_updates(manager: StateManager, tmp_path: Path) -> None:
    assert manager.update_project_state(None, status="x") is False
    assert manager.update_project_state("../escape", status="x") is True
    state_file, _ = manager._legacy_project_state_paths("../escape")
    assert Path(state_file).parent == tmp_path / "tasks" / "project_states"
    assert manager.update_project_state("project", bad=object()) is False
