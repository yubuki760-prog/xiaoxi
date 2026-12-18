"""写作中心键盘/缩放之外的完整路径可访问性回归。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from core.gui_writing_center import WritingCenter
from core.gui_writing_center_tooltips import TreePathTooltip
from tests.test_writing_center_widget import Commands


@pytest.fixture
def tree_root():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    tree = ttk.Treeview(root, columns=("name", "path"), show="headings")
    tree.pack()
    yield root, tree
    for center in root.winfo_children():
        for name in ("_chapter_path_tooltip", "_project_path_tooltip"):
            tooltip = getattr(center, name, None)
            if tooltip is not None:
                tooltip.hide()
    root.update_idletasks()
    root.destroy()


def test_path_tooltip_shows_full_value_only_on_path_column(tree_root, monkeypatch):
    _root, tree = tree_root
    full_path = "D:/very/long/nested/project/06_导出/全书合订/第001章.md"
    tree.insert("", tk.END, iid="row-1", values=("书名", full_path))
    tip = TreePathTooltip(tree, path_column="#2")
    monkeypatch.setattr(tree, "identify_row", lambda _y: "row-1")
    monkeypatch.setattr(tree, "identify_column", lambda _x: "#1")
    event = SimpleNamespace(x=10, y=10, x_root=100, y_root=100)
    tip.on_motion(event)
    assert tip.tip_window is None

    monkeypatch.setattr(tree, "identify_column", lambda _x: "#2")
    tip.on_motion(event)
    assert tip.tip_window is not None
    assert tip.label_var.get() == full_path
    tip.hide()
    assert tip.tip_window is None


def _dialog(root):
    return next(
        child for child in root.winfo_children()
        if isinstance(child, tk.Toplevel) and child.winfo_exists()
    )


def _buttons(widget):
    found = []
    if isinstance(widget, ttk.Button):
        found.append(widget)
    for child in widget.winfo_children():
        found.extend(_buttons(child))
    return found


def test_full_generation_preflight_shows_real_scope_and_model(tree_root, monkeypatch):
    from core import gui_writing_generation as generation

    root, _tree = tree_root
    center = WritingCenter(root, commands=Commands())
    center._project_snapshot = {
        "project": {"name": "预检书", "chapters_written": 3, "chapters_total": 40},
    }
    center.commands.provider = "local_gguf"
    shown = []
    monkeypatch.setattr(generation.messagebox, "askyesno", lambda title, text, **_kwargs: shown.append(text) or False)
    invoked = []
    monkeypatch.setattr(center, "invoke_action", lambda *args, **kwargs: invoked.append((args, kwargs)))
    assert generation.start_full_generation(center) is None
    assert invoked == []
    assert "40" in shown[0]
    assert "local_gguf" in shown[0]
    assert "不编造金额" in shown[0]

    monkeypatch.setattr(generation.messagebox, "askyesno", lambda *_args, **_kwargs: True)
    generation.start_full_generation(center)
    assert invoked[-1][0] == ("writing.full",)
    assert invoked[-1][1]["confirmed"] is True
    assert "start" not in invoked[-1][1]["extra_args"]
    assert invoked[-1][1]["extra_args"]["end"] == 40


def test_full_generation_blocks_when_plan_already_complete(tree_root, monkeypatch):
    from core import gui_writing_generation as generation

    root, _tree = tree_root
    center = WritingCenter(root, commands=Commands())
    center._project_snapshot = {"project": {"chapters_written": 40, "chapters_total": 40}}
    invoked = []
    monkeypatch.setattr(center, "invoke_action", lambda *args, **kwargs: invoked.append(args))
    assert generation.start_full_generation(center) is None
    assert invoked == []
    assert "已写满" in center.detail_var.get()


def test_pause_help_matches_bookrun_safe_stop_semantics(tree_root):
    root, _tree = tree_root
    center = WritingCenter(root, commands=Commands())
    center.pause_unsupported()
    message = center.detail_var.get()
    assert "暂不支持安全暂停" in message
    assert "安全点后停止" in message
    assert "从下一章继续" in message


def test_keyboard_tab_reaches_primary_actions_without_mouse(tree_root):
    root, _tree = tree_root
    center = WritingCenter(root, commands=Commands())
    center.pack()
    root.update_idletasks()
    root.deiconify()
    root.focus_force()
    center.focus_set()
    root.update()
    focused = []
    for _ in range(4):
        root.focus_get().event_generate("<Tab>")
        root.update()
        current = root.focus_get()
        if current is not None:
            focused.append(str(current))
    assert len(focused) >= 3
    assert len(set(focused)) >= 2


def test_migration_button_confirmation_and_report_path(tree_root, monkeypatch):
    from core import gui_writing_center_actions as actions_module
    from core.writing_command_service import CommandResult

    root, _tree = tree_root
    center = WritingCenter(root, commands=Commands())
    monkeypatch.setattr(actions_module.messagebox, "askyesno", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(center, "refresh_projects", lambda: None)
    result = CommandResult(True, "migration_completed", "迁移完成", {
        "migration_report_path": "data/runtime/writing_plan_migration.json",
    })
    monkeypatch.setattr(center, "invoke_action", lambda *args, **kwargs: result)
    center.migrate_global_plans()
    assert center._report_paths["migration"].endswith("writing_plan_migration.json")
    assert "迁移完成" in center.detail_var.get()


def test_new_project_dialog_has_cancel_and_escape_close(tree_root):
    root, _tree = tree_root
    center = WritingCenter(root, commands=Commands())
    center.show_new_project_dialog()
    dialog = _dialog(root)
    cancel = next(button for button in _buttons(dialog) if "取消" in button.cget("text"))
    cancel.invoke()
    root.update_idletasks()
    assert not dialog.winfo_exists()

    center.show_new_project_dialog()
    dialog = _dialog(root)
    entry = dialog._writing_fields["title"]
    title_entry = next(
        child for child in dialog.winfo_children()
        if isinstance(child, ttk.Entry) and child.cget("textvariable") == str(entry)
    )
    title_entry.focus_force()
    root.update()
    title_entry.event_generate("<Escape>")
    root.update()
    assert not dialog.winfo_exists()


def test_new_project_dialog_actions_fit_at_150_percent_scaling(tree_root):
    root, _tree = tree_root
    old_scaling = root.tk.call("tk", "scaling")
    root.tk.call("tk", "scaling", 1.5 * 96 / 72)
    try:
        center = WritingCenter(root, commands=Commands())
        center.show_new_project_dialog()
        root.update()
        dialog = _dialog(root)
        dialog.update_idletasks()
        right = max(button.winfo_rootx() + button.winfo_width() for button in _buttons(dialog))
        bottom = max(button.winfo_rooty() + button.winfo_height() for button in _buttons(dialog))
        assert right <= dialog.winfo_rootx() + dialog.winfo_width()
        assert bottom <= dialog.winfo_rooty() + dialog.winfo_height()
        dialog.destroy()
    finally:
        root.tk.call("tk", "scaling", old_scaling)
