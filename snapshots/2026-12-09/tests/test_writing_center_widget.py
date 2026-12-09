"""写作中心独立 Tk 组件：真实控件树、七状态、分页与命令绑定。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import pytest

from core.gui_writing_center import WritingCenter, writing_state


class Commands:
    def __init__(self):
        self.requests = []
        self.results = {}

    def execute(self, request):
        self.requests.append(request)
        from core.writing_command_service import CommandResult

        return self.results.get(request.command_id) or CommandResult(True, "accepted", "ok")


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    window.withdraw()
    yield window
    window.destroy()


def _project():
    return {
        "project_id": "p1", "name": "测试书", "task_id": "task-1",
        "chapters_written": 12, "chapters_total": 40, "task_status": "in_progress",
        "has_active_run": False, "recoverable_runs": [], "path": "/tmp/p1",
    }


def test_seven_states_honest_labels_and_primary_actions():
    cases = {
        "empty": ("还没有项目", ["新建小说", "选择已有书稿"]),
        "outline_ready": ("大纲已就绪", ["开始写第一章"]),
        "writing": ("正在写作", ["停止"]),
        "stopped": ("已安全停止", ["继续上次写作"]),
        "blocked": ("需要处理异常", ["查看缺失与失败"]),
        "completed": ("正式完成", ["终审与导出"]),
        "partial": ("部分完成", ["查看缺失与失败"]),
    }
    for state, (label, buttons) in cases.items():
        snapshot = {"state": state, "project": _project()}
        view = writing_state(snapshot)
        assert label in view["headline"]
        assert set(buttons) <= {action["label"] for action in view["primary_actions"]}
        if state == "partial":
            assert view["status_tone"] == "warning"


def test_render_hides_technical_ids_and_localizes_task_status(root):
    center = WritingCenter(root, commands=Commands())
    center.render({
        "state": "writing",
        "project": {**_project(), "task_status": ""},
        "run": {"run_id": "run-demo"},
    })
    assert center.progress_var.get().endswith("任务 生成与质检进行中")
    assert "run-demo" not in center.detail_var.get()
    assert center.technical.visible.get() is False
    assert center.technical.text.get() == ""
    center.technical.visible.set(True)
    center.technical._refresh()
    assert "run-demo" in center.technical.text.get()


def test_project_origin_is_chinese_and_search_matches_chinese_label(root):
    center = WritingCenter(root, commands=Commands())
    center._projects = [
        {**_project(), "origin": "formal"},
        {**_project(), "project_id": "smoke", "name": "测试书", "origin": "test"},
    ]
    center._filter_projects()
    values = [center.project_tree.item(row, "values") for row in center.project_tree.get_children()]
    assert values[0][1] == "正式项目"
    assert values[1][1] == "测试项目"


def test_widget_builds_five_tabs_and_forwards_command(root):
    center = WritingCenter(root, commands=Commands())
    center.pack(fill=tk.BOTH, expand=True)
    root.update_idletasks()
    assert center.notebook.tabs().__len__() == 5
    texts = []

    def walk(widget):
        try:
            if "text" in widget.keys():
                texts.append(str(widget.cget("text")))
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            walk(child)

    walk(center)
    tab_texts = [center.notebook.tab(tab, "text") for tab in center.tabs.values()]
    assert {"写作", "任务与异常", "章节与产出", "审计与导出", "项目"} <= set(tab_texts)
    assert "写下一章" in texts
    center.render({"state": "stopped", "project": _project(), "run": {"run_id": "run-1"}})
    root.update_idletasks()
    assert "继续上次写作" in center.action_frame.winfo_children()[0].cget("text")
    center.invoke_action("task.resume")
    assert center.commands.requests[-1].command_id == "task.resume"


def test_chapter_list_is_paginated(root):
    center = WritingCenter(root, commands=Commands(), page_size=20)
    rows = [{"chapter": i, "state": "passed", "label": "正式"} for i in range(1, 501)]
    center.render_chapters(rows)
    assert center.visible_row_count() == 20
    center.next_page()
    assert center.page_index == 1
    assert center.visible_row_count() == 20
    center.previous_page()
    assert center.page_index == 0


def test_resource_open_uses_injected_controlled_callback(root):
    opened = []
    center = WritingCenter(root, commands=Commands(), open_resource=opened.append)
    center.render_chapters([{"chapter": 1, "state": "passed", "path": "book/001.md"}])
    # 章节树 iid 由 Tk 自动生成，直接选择第一行。
    children = center.tree.get_children()
    center.tree.selection_set(children[0])
    center.open_selected_resource()
    assert opened == ["book/001.md"]
    center.render_results({"rows": [], "report_paths": {"markdown": "report.md"}})
    center.open_report_resource()
    assert opened[-1] == "report.md"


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


def test_switch_cancellation_sends_no_command(root, monkeypatch):
    from core import gui_writing_center as module

    commands = Commands()
    center = WritingCenter(root, commands=commands)
    center._projects = [{"project_id": "p1", "name": "第一本", "path": "/books/p1"}]
    center._filter_projects()
    center.project_tree.selection_set("p1")
    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args, **kwargs: False)
    assert center.switch_selected_project() is None
    assert commands.requests == []


def test_new_project_wizard_three_numeric_inputs_and_single_submit(root, monkeypatch):
    from core import gui_writing_center as module

    center = WritingCenter(root, commands=Commands())
    submissions = []
    monkeypatch.setattr(center, "invoke_action", lambda *args, **kwargs: submissions.append(kwargs))
    monkeypatch.setattr(module.messagebox, "showwarning", lambda *args, **kwargs: None)
    for values, expected in (
        ({"title": "空数字", "chapters": "", "words": ""}, (None, None)),
        ({"title": "指定章数", "chapters": "30", "words": ""}, (30, None)),
        ({"title": "指定字数", "chapters": "", "words": "180000"}, (None, 180000)),
    ):
        spec = center._wizard_spec(values)
        assert spec.get("total_chapters") == expected[0]
        assert spec.get("total_word_count") == expected[1]
    center.show_new_project_dialog()
    dialog = next(child for child in center.winfo_toplevel().winfo_children() if isinstance(child, tk.Toplevel))
    variables = dialog._writing_fields
    variables["title"].set("一次提交")
    buttons = []

    def collect(widget):
        if isinstance(widget, ttk.Button):
            buttons.append(widget)
        for child in widget.winfo_children():
            collect(child)

    collect(dialog)
    submit = next(button for button in buttons if "只创建项目" in button.cget("text"))
    submit.invoke()
    assert len(submissions) == 1
    assert submissions[0]["extra_args"]["create_outline"] is False
    assert submissions[0]["extra_args"]["spec"]["title"] == "一次提交"
    assert not dialog.winfo_exists()


def test_s2_controls_require_confirmation_and_forward_run_context(root, monkeypatch):
    from core import gui_writing_center as module

    commands = Commands()
    center = WritingCenter(root, commands=commands)
    center._active_run = {"run_id": "run-1"}
    row = {
        "chapter": 2, "pending_s2": True, "can_decide_s2": True,
        "decision_hint": "可能缺少前章事实", "label": "S2 章纲（不是正文）",
    }
    center.render_results({"rows": [row], "report_paths": {}})
    root.update_idletasks()
    assert "不是正文" in center.s2_var.get() or "前章事实" in center.s2_var.get()
    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args, **kwargs: False)
    assert center.decide_s2(row, "independent") is None
    assert commands.requests == []
    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args, **kwargs: True)
    center.decide_s2(row, "independent")
    request = commands.requests[-1]
    assert request.command_id == "task.decide_s2"
    assert request.run_id == "run-1" and request.args["chapter"] == 2
    assert request.args["decision"] == "independent" and request.confirmed is True

    center.render_results({"rows": [{**row, "can_decide_s2": False, "decision_hint": "硬阻断"}]})
    root.update_idletasks()
    independent = next(
        child for child in center.s2_actions.winfo_children()
        if isinstance(child, ttk.Button) and "独立继续" in child.cget("text")
    )
    assert "disabled" in str(independent.state())


def test_500_chapters_1000_problems_pagination_and_scan_budget():
    import time

    rows = []
    for chapter in range(1, 501):
        rows.append({"chapter": chapter, "state": "formal", "label": "正式"})
        for index in range(2):
            rows.append({
                "chapter": chapter, "state": "failed" if index == 0 else "candidate",
                "label": "失败稿" if index == 0 else "S2 章纲（非正文）",
                "path": f"04_正文/第{chapter:03d}章.md",
            })
    assert len(rows) == 1500
    started = time.perf_counter()
    pages = [rows[offset:offset + 100] for offset in range(0, len(rows), 100)]
    elapsed = time.perf_counter() - started
    assert len(pages) == 15
    assert all(len(page) <= 100 for page in pages)
    assert sum(1 for row in rows if row["state"] == "failed") == 500
    assert sum(1 for row in rows if row["state"] == "candidate") == 500
    # 确定性数据上的内存分页应远低于首屏 Tk 构建预算；不把它当 GUI P95。
    assert elapsed < 0.5


def test_destroy_cancels_polling_and_ignores_late_render(root):
    center = WritingCenter(root, commands=Commands())
    center.close()
    assert center.destroyed is True
    center.render({"state": "completed", "project": _project()})
    assert not center.action_frame.winfo_exists()
