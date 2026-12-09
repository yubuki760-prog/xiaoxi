"""N6 声音设置 Tk：显式保存、学习开关、偏好停用/删除。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core.gui_prose_settings import open_voice_settings
from core.prose_preference_learning import list_preferences, remember_preference
from core.prose_preference_policy import load_project_overrides
from tests.test_gui_prose_reading_states import root as root


def _buttons(widget):
    result = []
    for child in widget.winfo_children():
        if isinstance(child, ttk.Button):
            result.append(child)
        result.extend(_buttons(child))
    return result


def test_voice_settings_save_and_manage_preferences(root, tmp_path):
    remember_preference(
        tmp_path, settings={"project_learning": True}, remember=True,
        choice="用动作承接情绪，不重复解释", scene="动作后",
    )
    saved = []
    window = open_voice_settings(root, project_dir=str(tmp_path), on_saved=saved.append)
    root.update_idletasks()
    buttons = _buttons(window)
    next(button for button in buttons if button.cget("text") == "保存设置").invoke()
    overrides = load_project_overrides(tmp_path)
    assert overrides["meme_policy"] == "minimal"
    assert overrides["project_learning"] is False
    assert saved and saved[0]["project_learning"] is False

    listbox = next(child for child in window.winfo_children() if isinstance(child, tk.Listbox))
    assert listbox.size() == 1
    listbox.selection_set(0)
    next(button for button in buttons if button.cget("text") == "停用所选").invoke()
    assert list_preferences(tmp_path)[0]["enabled"] is False
    listbox.selection_set(0)
    next(button for button in buttons if button.cget("text") == "删除所选").invoke()
    assert list_preferences(tmp_path) == []
    assert window.voice_status.get() == "已保存；仅对当前项目生效。"
    window.destroy()
