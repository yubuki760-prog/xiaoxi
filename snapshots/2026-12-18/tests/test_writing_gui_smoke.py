"""真实 Tk：主 GUI 写作中心入口、窗口挂载与关闭。"""
from __future__ import annotations

import tkinter as tk
from typing import Any, cast

import pytest

import core.gui as gui_module
from core.writing_command_service import CommandResult


class Controller:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.topic_manager = None
        self.current_topic = "default"

    def shutdown(self):
        return {"status": "stopped"}

    def writing_commands(self):
        class Commands:
            def execute(self, request):
                return CommandResult(True, "accepted", "ok")

        return Commands()

    def get_current_writing_context(self):
        return {"project": {"name": "Tk测试书", "chapters_written": 1, "chapters_total": 10}}

    def get_active_book_run(self, run_id=""):
        return None


class MacroRecorder:
    def list_macros(self):
        return []


class PluginManager:
    plugins = {}


class FakeGlobalKeyboard:
    def __init__(self):
        self.handles = []

    def add_hotkey(self, *_args, **_kwargs):
        handle = object()
        self.handles.append(handle)
        return handle

    def remove_hotkey(self, handle):
        self.handles.remove(handle)


def test_closing_gui_unregisters_its_global_hotkeys(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    keyboard = FakeGlobalKeyboard()
    monkeypatch.setitem(__import__("sys").modules, "keyboard", keyboard)
    monkeypatch.setattr(gui_module.messagebox, "askokcancel", lambda *args: True)
    monkeypatch.setattr(gui_module, "AIController", Controller)
    monkeypatch.setattr(gui_module, "MacroRecorder", lambda **kwargs: MacroRecorder())
    monkeypatch.setattr(gui_module, "PluginManager", lambda **kwargs: PluginManager())
    app = gui_module.CompleteAssistantGUI(root, startup_result=None)

    assert len(keyboard.handles) >= 6
    app.on_closing()
    assert keyboard.handles == []


def test_tray_ipc_opens_writing_center_only_once(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    monkeypatch.setattr(gui_module.messagebox, "askokcancel", lambda *args, **kwargs: True)
    monkeypatch.setattr(gui_module, "AIController", Controller)
    monkeypatch.setattr(gui_module, "MacroRecorder", lambda **kwargs: MacroRecorder())
    monkeypatch.setattr(gui_module, "PluginManager", lambda **kwargs: PluginManager())
    app = None
    try:
        app = gui_module.CompleteAssistantGUI(root, startup_result=None)
        opened = []
        monkeypatch.setattr(app, "open_writing_center", lambda **kwargs: opened.append(kwargs))
        monkeypatch.setattr(
            "core.writing_entry_ipc.consume_writing_center_request",
            lambda: {"request_id": "r1", "resume": False},
        )
        app._poll_writing_center_ipc()
        assert opened == [{"resume": False}]
        app._main_closing = True
        app._poll_writing_center_ipc()
        assert opened == [{"resume": False}]
    finally:
        if app is not None:
            app._main_closing = False
            app.on_closing()
        try:
            root.destroy()
        except tk.TclError:
            pass


def test_tray_resume_passes_intent_through_single_open_entry(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    monkeypatch.setattr(gui_module.messagebox, "askokcancel", lambda *args, **kwargs: True)
    monkeypatch.setattr(gui_module, "AIController", Controller)
    monkeypatch.setattr(gui_module, "MacroRecorder", lambda **kwargs: MacroRecorder())
    monkeypatch.setattr(gui_module, "PluginManager", lambda **kwargs: PluginManager())
    app = gui_module.CompleteAssistantGUI(root, startup_result=None)
    opened = []
    monkeypatch.setattr(app, "open_writing_center", lambda **kwargs: opened.append(kwargs))
    monkeypatch.setattr(
        "core.writing_entry_ipc.consume_writing_center_request",
        lambda: {"request_id": "r2", "resume": True},
    )
    try:
        app._poll_writing_center_ipc()
        assert opened == [{"resume": True}]
    finally:
        app._main_closing = False
        app.on_closing()
        try:
            root.destroy()
        except tk.TclError:
            pass


def test_main_gui_button_opens_and_closes_writing_center(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    monkeypatch.setattr(gui_module.messagebox, "askokcancel", lambda *args, **kwargs: True)
    monkeypatch.setattr(gui_module, "AIController", Controller)
    monkeypatch.setattr(gui_module, "MacroRecorder", lambda **kwargs: MacroRecorder())
    monkeypatch.setattr(gui_module, "PluginManager", lambda **kwargs: PluginManager())
    app = None
    try:
        app = gui_module.CompleteAssistantGUI(root, startup_result=None, project_id="p-smoke")
        root.update_idletasks()
        assert callable(app.open_writing_center)
        widget = app.open_writing_center()
        root.update_idletasks()
        assert app._writing_center_window.winfo_exists()
        assert len(widget.notebook.tabs()) == 5
        assert "Tk测试书" in widget.project_var.get()
        app._writing_center_close()
        root.update_idletasks()
        assert app._writing_center_window is None
    finally:
        if app is not None:
            app.on_closing()
        try:
            root.destroy()
        except tk.TclError:
            pass


def test_input_text_helpers_support_entry_and_scrolledtext():
    from tkinter import scrolledtext, ttk

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    app = gui_module.CompleteAssistantGUI.__new__(gui_module.CompleteAssistantGUI)
    try:
        for widget in (ttk.Entry(root), tk.Entry(root), scrolledtext.ScrolledText(root)):
            cast(Any, app).input = widget
            if isinstance(widget, tk.Entry):
                widget.insert(0, " 你好 ")
            else:
                widget.insert("1.0", " 你好 ")
            assert app._get_input_text() == "你好"
            app._clear_input_text()
            assert app._get_input_text() == ""
            widget.destroy()
    finally:
        root.destroy()
