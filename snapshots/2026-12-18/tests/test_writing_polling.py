"""写作中心后台刷新：磁盘读取离开 Tk 主线程，销毁后不回投。"""
from __future__ import annotations

import threading
import time
import tkinter as tk

import pytest

from core.gui_writing_center import WritingCenter
from tests.test_writing_center_widget import Commands


@pytest.fixture
def center():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    widget = WritingCenter(root, commands=Commands(), refresh_ms=600000)
    widget.pack()
    root.update()
    yield root, widget
    widget.close()
    root.destroy()


def test_poll_reads_off_tk_thread_and_renders_on_main(center):
    root, widget = center
    tk_thread = threading.get_ident()
    observed = []

    def refresh():
        observed.append(("read", threading.get_ident()))
        return {"state": "writing", "project": {"name": "后台书", "chapters_written": 2, "chapters_total": 10}}

    rendered = []
    original_render = widget.render

    def render(snapshot):
        rendered.append(threading.get_ident())
        return original_render(snapshot)

    widget.render = render
    widget.start_polling(refresh)
    widget._poll()
    deadline = time.time() + 3
    while not rendered and time.time() < deadline:
        root.update_idletasks()
        root.update()
        time.sleep(0.02)
    assert observed
    assert observed[0][1] != tk_thread
    assert rendered == [tk_thread]
    assert "后台书" in widget.project_var.get()


def test_close_while_worker_running_does_not_render_late(center):
    _root, widget = center
    started = threading.Event()
    release = threading.Event()

    def refresh():
        started.set()
        release.wait(2)
        return {"state": "completed", "project": {"name": "迟到数据"}}

    widget.start_polling(refresh)
    widget._poll()
    assert started.wait(2)
    widget.close()
    release.set()
    time.sleep(0.15)
    assert widget.destroyed is True
    assert widget.status_var.get() != "迟到数据"
