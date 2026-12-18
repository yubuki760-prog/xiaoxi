"""写作中心项目搜索、切换、目录诊断与修复动作。"""

from __future__ import annotations

from core.gui_writing_center import WritingCenter
from tests.writing_center_fixtures import Commands
from tests.writing_center_fixtures import root  # noqa: F401

def test_project_search_selection_and_new_prompt(root, monkeypatch):
    from core import gui_writing_center as module

    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args, **kwargs: True)
    commands = Commands()
    center = WritingCenter(root, commands=commands)
    center._projects = [
        {"project_id": "p1", "name": "第一本", "path": "/books/p1", "origin": "formal"},
        {"project_id": "p2", "name": "第二本", "path": "/books/p2", "origin": "formal"},
    ]
    center._filter_projects()
    assert len(center.project_tree.get_children()) == 2
    center.project_search_var.set("第二")
    assert center.project_tree.get_children() == ("p2",)
    center.project_tree.selection_set("p2")
    center.switch_selected_project()
    request = next(item for item in reversed(commands.requests) if item.command_id == "project.switch")
    assert request.project_id == "p2"
    prompt = center._new_project_prompt({"title": "新书", "chapters": "", "words": ""})
    assert "书名：新书" in prompt and "按题材派生" in prompt

def test_project_directory_clear_diagnostic_and_repair_actions(root, monkeypatch):
    from core import gui_writing_center as module

    commands = Commands()
    center = WritingCenter(root, commands=commands)
    project = {
        "project_id": "p1", "name": "旧书", "path": "/books/p1",
        "path_status": "stale_project_dir", "stale_project_dir": "D:/old/p1",
        "task_id": "task-1", "plan_path": "/books/p1/system/task_plans/task-1.json",
        "repair_candidates": [{"path": "/books/p1", "match_reason": "project_id_exact"}],
    }
    center._projects = [project]
    center._filter_projects()
    center.project_tree.selection_set("p1")
    center.render({"project": project})
    monkeypatch.setattr(module.filedialog, "askdirectory", lambda *args, **kwargs: "/books/p1")
    center.open_selected_project_directory()
    assert commands.requests[-1].command_id == "project.open_directory"
    assert commands.requests[-1].project_dir == "/books/p1"

    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args, **kwargs: True)
    center.clear_selected_project()
    clear_request = next(item for item in reversed(commands.requests) if item.command_id == "project.clear")
    assert clear_request.confirmed is True

    center.copy_entry_diagnostic()
    assert commands.requests[-1].command_id == "diagnostic.copy"

    preview = {
        "plan_path": project["plan_path"], "selected_dir": "/books/p1",
        "task_id": "task-1", "project_id": "p1", "stale_project_dir": "D:/old/p1",
        "original_sha256": "abc", "requires_confirmation": True,
    }
    center._projects = [project]
    center._filter_projects()
    center.project_tree.selection_set("p1")
    from core.writing_command_service import CommandResult

    commands.results["project.repair"] = CommandResult(
        True, "repair_preview", "预览", {"preview": preview},
    )
    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args, **kwargs: True)
    center.repair_selected_project()
    assert center._repair_previews["p1"]["original_sha256"] == "abc"
    assert commands.requests[-1].args["apply"] is True
