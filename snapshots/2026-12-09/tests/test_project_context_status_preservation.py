"""切换/重启工程时，PSM 必须先恢复磁盘状态，禁止空内存 none 覆盖已有授权。"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import project_state_manager as psm_module
from core.project_state_manager import ProjectStateManager, ProjectStatus


@pytest.fixture()
def manager(tmp_path, monkeypatch):
    ProjectStateManager.reset_instance_for_test()
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy")
    psm = ProjectStateManager()
    psm.initialize()
    monkeypatch.setattr(psm, "_sync_to_state_bus_locked", lambda: None)
    yield psm
    ProjectStateManager.reset_instance_for_test()


def _project(tmp_path: Path, status: str = "in_progress") -> Path:
    project = tmp_path / "novel_projects" / "p-restart"
    (project / "system").mkdir(parents=True)
    state = {
        "project_id": "p-restart",
        "task_id": "task-1",
        "project_dir": str(project),
        "status": status,
        "spec_confirmed": True,
        "outline_exists": True,
        "outline_confirmed": True,
        "creation_allowed": True,
        "total_chapters": 8,
        "title": "雨夜修件人",
        "genre": "悬疑",
    }
    (project / "system" / "project_state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8",
    )
    return project


def test_set_project_info_loads_existing_state_before_first_write(manager, tmp_path):
    project = _project(tmp_path)

    manager.set_project_info(
        project_id="p-restart", task_id="task-1", project_dir=str(project),
        title="雨夜修件人", source="restart_test",
    )

    state = manager.get_state()
    assert state.status is ProjectStatus.IN_PROGRESS
    assert state.outline_confirmed is True
    assert state.creation_allowed is True
    saved = json.loads((project / "system" / "project_state.json").read_text(encoding="utf-8"))
    assert saved["status"] == "in_progress"
    assert saved["outline_confirmed"] is True


def test_set_project_info_does_not_replace_other_active_project(manager, tmp_path):
    first = _project(tmp_path / "first")
    manager.set_project_info(project_id="p-first", project_dir=str(first))
    second = _project(tmp_path / "second")

    manager.set_project_info(
        project_id="p-restart", task_id="task-1", project_dir=str(second),
    )

    assert manager.get_state().status is ProjectStatus.IN_PROGRESS
    assert manager.get_task_id() == "task-1"


def test_directory_alias_does_not_block_stored_project_identity(manager, tmp_path):
    project = tmp_path / "novel_projects" / "悬疑_作品_aa2d5372ed33"
    (project / "system").mkdir(parents=True)
    state = {
        "project_id": "aa2d5372ed33", "task_id": "task-1",
        "project_dir": str(project), "status": "in_progress",
        "spec_confirmed": True, "outline_confirmed": True, "creation_allowed": True,
    }
    (project / "system" / "project_state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8",
    )

    manager.set_project_info(
        project_id="悬疑_作品_aa2d5372ed33", task_id="task-1",
        project_dir=str(project),
    )

    assert manager.get_state().project_id == "aa2d5372ed33"
    assert manager.get_state().status is ProjectStatus.IN_PROGRESS


def test_existing_target_state_load_failure_blocks_identity_overwrite(manager, tmp_path):
    project = _project(tmp_path)
    path = project / "system" / "project_state.json"
    path.write_text("{broken json", encoding="utf-8")

    manager.set_project_info(
        project_id="p-restart", task_id="task-1", project_dir=str(project),
    )

    assert manager.recovery_required is True
    assert path.read_text(encoding="utf-8") == "{broken json"
    assert manager.get_state().project_id == ""
