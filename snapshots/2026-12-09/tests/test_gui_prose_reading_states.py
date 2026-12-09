"""N6 真实 Tk：七种状态渲染、无死按钮、diff 与采纳/撤销命令到达服务。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import pytest

from core.gui_prose_reading_panel import ReadingPanelController

TEXT = "林远有三张工牌。他站在西门。"


@pytest.fixture(scope="module")
def root():
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    window.withdraw()
    yield window
    window.destroy()


class FakeService:
    def __init__(self):
        self.calls = []
        self.project_dir = "."
        self.store = self
        self.remember = False

    def authoritative_content(self, chapter):
        return TEXT

    def dispatch(self, panel, command_id, payload):
        self.calls.append((command_id, payload))
        if command_id.startswith("adopt:"):
            return {"status": "accepted"}
        if command_id.startswith("revert:"):
            return {"status": "reverted"}
        return {"status": "ignored", "message": "已忽略。"}


def _cold(status="ok", findings=None, **kwargs):
    return {"status": status, "evaluated": status in {"ok", "no_findings"},
            "findings": findings or [], **kwargs}


def _finding(confidence="high"):
    return {"id": "f1", "start": 0, "end": 4, "evidence": TEXT[:4],
            "why": "动作后重复解释", "suggestion": "删去解释", "confidence": confidence}


def _all_buttons(widget):
    result = []
    for child in widget.winfo_children():
        if isinstance(child, ttk.Button):
            result.append(child)
        result.extend(_all_buttons(child))
    return result


def _render(root, cold, revision=None, conflict=False, batch=None, service=None):
    service = service or FakeService()
    controller = ReadingPanelController(root, text=TEXT, chapter=1, project_id="p1", service=service)
    controller.panel.render(cold, revision=revision, conflict=conflict, batch=batch)
    controller.render()
    root.update_idletasks()
    return controller, service


def test_seven_states_render_honestly_with_controls(root):
    cases = [
        (_cold(status="no_findings"), None, False, None, "没有发现明显影响阅读"),
        (_cold(findings=[_finding()]), None, False, None, "找到 1 处"),
        (_cold(findings=[_finding("low")]), None, False, None, "低置信建议默认折叠"),
        (_cold(status="timeout", evaluated=False), None, False, None, "冷读超时"),
        (_cold(), {"candidate_hash": "c1", "base_hash": __import__("hashlib").sha256(TEXT.encode()).hexdigest(),
                   "candidate_text": "新正文", "safe": True, "spans": []}, False, None, "请比较原稿与修订稿"),
        (_cold(), {"candidate_hash": "c1", "base_hash": "old-hash", "safe": True, "spans": []}, True, None, "旧 diff 已失效"),
        (None, None, False, {"batch_id": "b1", "running": True, "chapters": [1, 2], "completed": 1, "max_calls": 2},
         "批量冷读进行中"),
    ]
    for cold, revision, conflict, batch, expected in cases:
        controller, _service = _render(root, cold, revision, conflict, batch)
        assert expected in controller.status.get()
        assert controller.panel.view["state"]
        for button in _all_buttons(controller.commands_frame):
            assert button.winfo_exists()


def test_finding_options_and_adopt_revert_dispatch_to_service(root):
    revision = {
        "candidate_hash": "c1", "base_hash": __import__("hashlib").sha256(TEXT.encode()).hexdigest(),
        "candidate_text": "林远攥着三张工牌。", "safe": True, "spans": [],
        "adopted": True, "previous_accepted_hash": "old",
    }
    controller, service = _render(root, _cold(findings=[_finding()]), revision=revision)
    buttons = _all_buttons(controller.findings_frame)
    assert {"局部修改", "保留", "忽略"} <= {button.cget("text") for button in buttons}
    ignore = next(button for button in buttons if button.cget("text") == "忽略")
    ignore.invoke()
    assert service.calls and service.calls[-1][0].startswith("ignore:")

    adopt = next(button for button in _all_buttons(controller.commands_frame) if "采纳" in button.cget("text"))
    controller.remember_var.set(True)
    adopt.invoke()
    assert service.remember is True
    assert any(command.startswith("adopt:") for command, _payload in service.calls)

    revert = next(button for button in _all_buttons(controller.commands_frame) if "撤销" in button.cget("text"))
    revert.invoke()
    assert any(command.startswith("revert:") for command, _payload in service.calls)


def test_low_confidence_findings_are_hidden_until_expanded(root):
    controller, _service = _render(root, _cold(findings=[_finding("low")]))
    assert len(controller.findings_frame.winfo_children()) == 1
    controller.show_low_confidence.set(True)
    root.update_idletasks()
    assert len(controller.findings_frame.winfo_children()) == 2
    assert any(isinstance(child, ttk.Frame) for child in controller.findings_frame.winfo_children())


def test_adoption_preview_shows_seven_derived_targets_without_effect_replay(root):
    from core.projection_impact import derived_impact_preview

    revision = {
        "candidate_hash": "c1", "base_hash": "old-hash",
        "candidate_text": "新正文", "safe": True, "spans": [],
        "derived_impact": derived_impact_preview(1, "old-hash"),
    }
    controller, _service = _render(root, _cold(), revision=revision)
    assert "7 类派生数据" in controller.impact_var.get()
    assert "不重复发放" in controller.impact_var.get()
    controller.show_impact.set(True)
    root.update_idletasks()
    assert len(controller.impact_detail.winfo_children()) == 7

    legacy = dict(revision)
    legacy.pop("derived_impact")
    old_controller, _ = _render(root, _cold(), revision=legacy)
    assert "7 类派生数据" in old_controller.impact_var.get()


def test_stop_request_keeps_batch_progress_and_shows_boundary(root):
    class StopService(FakeService):
        def dispatch(self, panel, command_id, payload):
            self.calls.append((command_id, payload))
            if command_id.startswith("stop:"):
                return {"status": "stop_requested", "batch_id": "b1",
                        "message": "停止请求已记录；将在下一章开始前生效，不能中断正在进行的单次模型调用。"}
            return super().dispatch(panel, command_id, payload)

    batch = {"batch_id": "b1", "chapters": [1, 2], "max_calls": 2,
             "running": True, "confirmed": True, "completed": 1}
    controller, service = _render(root, None, batch=batch, service=StopService())
    stop = next(button for button in _all_buttons(controller.commands_frame)
                if button.cget("text") == "停止批量")
    stop.invoke()
    root.update_idletasks()
    assert "不能中断正在进行的单次模型调用" in controller.status.get()
    assert controller.panel.view["state"] == "batch_running"
    assert controller.panel.view["batch"]["scope"] == [1, 2]
    assert any(command.startswith("stop:") for command, _payload in service.calls)


def test_real_cold_read_button_uses_injected_caller_and_never_auto_calls(root):
    calls = []

    def caller(request, trigger="explicit"):
        calls.append((request, trigger))
        return _cold(findings=[_finding()])

    controller, _service = _render(root, None)
    assert calls == []
    controller.cold_read_call = caller
    controller.run_cold_read()
    root.update_idletasks()
    assert len(calls) == 1 and calls[0][1] == "explicit"
    assert controller.panel.view["findings"]
