"""关闭流程异常时，日志调用不能再次中断状态保存与窗口销毁。"""

from __future__ import annotations

import sys
import types

from core import gui


class _FakeAI:
    def __init__(self):
        self.shutdown_calls = 0

    def shutdown(self):
        self.shutdown_calls += 1


class _FakeRoot:
    def __init__(self):
        self.destroyed = 0

    def after_cancel(self, _after_id):
        return None

    def destroy(self):
        self.destroyed += 1


def _bare_gui(logs, fallback_calls):
    window = gui.CompleteAssistantGUI.__new__(gui.CompleteAssistantGUI)
    window._main_closing = False
    window._writing_ipc_after_id = ""
    window._writing_center_close = None
    window.ai_controller = _FakeAI()
    window.root = _FakeRoot()

    def add_log(msg):
        logs.append(msg)

    def fallback():
        fallback_calls.append("fallback")

    window.add_log = add_log
    window._save_all_state_fallback = fallback
    return window


def test_import_error_branch_calls_fallback_without_type_error(monkeypatch):
    logs = []
    fallback_calls = []
    window = _bare_gui(logs, fallback_calls)

    fake_module = types.SimpleNamespace(
        ShutdownPhase=types.SimpleNamespace(SAVE_BUSINESS_DATA="save"),
        get_shutdown_manager=lambda: (_ for _ in ()).throw(ImportError("missing")),
    )
    monkeypatch.setitem(sys.modules, "core.shutdown_manager", fake_module)

    window._save_all_state()

    assert fallback_calls == ["fallback"]
    assert any("ShutdownManager 不可用" in message for message in logs)


def test_shutdown_runtime_error_branch_calls_fallback_without_type_error(monkeypatch):
    logs = []
    fallback_calls = []
    window = _bare_gui(logs, fallback_calls)

    class _Manager:
        def register_shutdown(self, **_kwargs):
            return None

        def run_shutdown(self, **_kwargs):
            raise RuntimeError("shutdown boom")

    fake_module = types.SimpleNamespace(
        ShutdownPhase=types.SimpleNamespace(
            SAVE_BUSINESS_DATA="save",
            CLOSE_BUSINESS_MODULES="business",
            CLOSE_INFRASTRUCTURE="infra",
        ),
        get_shutdown_manager=lambda: _Manager(),
    )
    monkeypatch.setitem(sys.modules, "core.shutdown_manager", fake_module)

    window._save_all_state()

    assert fallback_calls == ["fallback"]
    assert any("统一关闭流程异常" in message for message in logs)


def test_on_closing_still_shuts_down_and_destroys_when_save_raises(monkeypatch):
    logs = []
    fallback_calls = []
    window = _bare_gui(logs, fallback_calls)
    window._save_all_state = lambda: (_ for _ in ()).throw(TypeError("logging boom"))
    monkeypatch.setattr(gui.messagebox, "askokcancel", lambda *_args, **_kwargs: True)

    window.on_closing()

    assert window.ai_controller.shutdown_calls == 1
    assert window.root.destroyed == 1
