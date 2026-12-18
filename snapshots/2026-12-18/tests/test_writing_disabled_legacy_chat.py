"""写作中心灰度关闭：真实 Tk 不接新入口，旧聊天仍可发送。"""
from __future__ import annotations

import contextlib
import sys
import tkinter as tk
from typing import Any, cast

import pytest

import core.gui as gui_module
from tests.test_writing_gui_smoke import Controller, MacroRecorder, PluginManager


class FakeKeyboard:
    def __init__(self):
        self.hotkeys = []
        self.fail = False

    def add_hotkey(self, *args, **_kwargs):
        if self.fail:
            message = "force tk fallback"
            raise RuntimeError(message)
        self.hotkeys.append(args)


@pytest.fixture
def running_gui(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        message = f"no display: {exc}"
        pytest.skip(message)
    root.withdraw()
    monkeypatch.setattr("core.config.WRITING_CENTER_ENABLED", False)
    monkeypatch.setattr(gui_module.messagebox, "askokcancel", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(gui_module, "AIController", Controller)
    monkeypatch.setattr(gui_module, "MacroRecorder", lambda **_kwargs: MacroRecorder())
    monkeypatch.setattr(gui_module, "PluginManager", lambda **_kwargs: PluginManager())
    monkeypatch.setattr(gui_module.CompleteAssistantGUI, "_check_ollama", lambda self: None)
    monkeypatch.setattr(gui_module.CompleteAssistantGUI, "_update_personality_display", lambda self: None)
    fake_keyboard = FakeKeyboard()
    monkeypatch.setitem(sys.modules, "keyboard", fake_keyboard)
    app = gui_module.CompleteAssistantGUI(root, startup_result=None)
    root.update_idletasks()
    try:
        yield root, app, fake_keyboard
    finally:
        app.on_closing()
        with contextlib.suppress(tk.TclError):
            root.destroy()


def test_disabled_writing_center_hides_all_new_entrypoints(running_gui, monkeypatch):
    root, app, fake_keyboard = running_gui
    assert all("ctrl+alt+w" not in str(item).lower() for item in fake_keyboard.hotkeys)
    fake_keyboard.fail = True
    app._setup_hotkeys()
    assert not root.bind_all("<Control-Alt-w>")
    assert not root.bind_all("<Control-Alt-W>")
    button_texts = []
    pending: list[Any] = [root]
    while pending:
        widget = pending.pop()
        if isinstance(widget, tk.Button):
            button_texts.append(str(widget.cget("text")))
        pending.extend(widget.winfo_children())
    assert "✍️ 写作中心" not in button_texts
    assert "📁 功能面板" in button_texts
    assert app._writing_ipc_after_id == ""
    consumed = []
    monkeypatch.setattr(
        "core.writing_entry_ipc.consume_writing_center_request",
        lambda: consumed.append("consumed"),
    )
    app._poll_writing_center_ipc()
    assert consumed == []


def test_disabled_tray_action_opens_legacy_gui_without_ipc(tmp_path, monkeypatch):
    import xiaoxi_background_agent as agent

    monkeypatch.setattr("core.config.WRITING_CENTER_ENABLED", False)
    opened = []
    monkeypatch.setattr(agent, "_open_gui", lambda root: opened.append(root))

    def forbid_ipc(*_args, **_kwargs):
        message = "disabled tray must not write writing-center IPC"
        raise AssertionError(message)

    monkeypatch.setattr("core.writing_entry_ipc.request_writing_center", forbid_ipc)
    agent._open_writing_center(tmp_path)
    assert opened == [tmp_path]


def test_legacy_chat_still_sends_when_writing_center_disabled(running_gui, monkeypatch):
    root, app, _fake_keyboard = running_gui
    asked = []
    cast(Any, app.ai_controller).ask_ai = lambda text: asked.append(text) or "旧聊天回复"

    class ImmediateThread:
        def __init__(self, target, daemon=False):
            assert isinstance(daemon, bool)
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(gui_module.threading, "Thread", ImmediateThread)
    app.input.insert("1.0", "旧聊天测试")
    app._send_btn.invoke()
    root.update()
    assert asked == ["旧聊天测试"]
    assert app.processing is False
    assert str(app._send_btn.cget("state")) == "normal"
