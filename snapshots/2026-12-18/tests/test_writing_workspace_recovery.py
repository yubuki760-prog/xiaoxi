"""Writing workspace restart, corrupt-field recovery and valid-entry retention tests."""
from __future__ import annotations

import json

import pytest

from core.writing_project_service import WritingProjectService
from tests.test_writing_project_service import _project


def test_workspace_last_formal_survives_restart_and_corruption(tmp_path):
    root = tmp_path / "novel_projects"
    project = _project(root, "作品_pid-a", pid="pid-a")
    workspace = tmp_path / "data" / "runtime" / "writing_workspace.json"
    service = WritingProjectService(root, workspace_path=workspace)
    service.remember_selection("pid-a", project, task_id="task-1", run_id="run-1")
    restored = WritingProjectService(root, workspace_path=workspace)
    state = restored.load_workspace()
    assert state["last_formal_project_id"] == "pid-a"
    assert state["last_task_id"] == "task-1"
    assert state["last_run_id"] == "run-1"
    assert state["show_test_projects"] is False
    assert restored.get_project().project_id == "pid-a"

    workspace.write_text("{broken", encoding="utf-8")
    corrupted = restored.load_workspace()
    assert corrupted["last_formal_project_id"] == ""
    assert corrupted["workspace_recovery"]["status"] == "corrupt_preserved"
    assert list(workspace.parent.glob("writing_workspace.corrupt-*.json"))


@pytest.mark.parametrize("registered", [None, [123, None, {"x": 1}], "not-a-list"])
def test_workspace_invalid_registered_paths_do_not_crash_project_list(tmp_path, registered):
    root = tmp_path / "novel_projects"
    _project(root, "作品_pid-a", pid="pid-a")
    workspace = tmp_path / "data" / "runtime" / "writing_workspace.json"
    workspace.parent.mkdir(parents=True)
    workspace.write_text(json.dumps({
        "last_formal_project_id": "pid-a",
        "registered_projects": registered,
        "recent_projects": None,
        "last_project_dir": ["not", "a", "path"],
    }, ensure_ascii=False), encoding="utf-8")

    service = WritingProjectService(root, workspace_path=workspace)
    projects = service.list_projects()
    recovered = service.load_workspace()

    assert any(item.project_id == "pid-a" for item in projects)
    assert recovered["registered_projects"] == []
    assert recovered["recent_projects"] == []
    assert recovered["last_project_dir"] == ""
    assert recovered["workspace_recovery"]["status"] == "invalid_fields_preserved"
    assert recovered["workspace_recovery"]["fields"]
    assert list(workspace.parent.glob("writing_workspace.corrupt-*.json"))


def test_workspace_invalid_entries_keep_valid_registered_path(tmp_path):
    root = tmp_path / "novel_projects"
    external = _project(tmp_path / "external", "external-book", pid="external-1")
    workspace = tmp_path / "workspace.json"
    workspace.write_text(json.dumps({
        "registered_projects": [123, str(external), None],
        "recent_projects": [None, "bad", {"project_dir": str(external)}, {"project_dir": 42}],
    }), encoding="utf-8")

    service = WritingProjectService(root, workspace_path=workspace)
    projects = service.list_projects()
    recovered = service.load_workspace()

    assert any(item.project_id == "external-1" for item in projects)
    assert recovered["registered_projects"] == [str(external)]
    assert recovered["recent_projects"] == [{"project_dir": str(external)}]
