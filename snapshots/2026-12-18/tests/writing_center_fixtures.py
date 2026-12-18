"""写作中心 Tk 测试的共享命令总线与隐藏窗口夹具。"""

from __future__ import annotations

import tkinter as tk

import pytest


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
