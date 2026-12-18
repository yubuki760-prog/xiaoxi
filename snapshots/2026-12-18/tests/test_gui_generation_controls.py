# -*- coding: utf-8 -*-
"""GUI 生成控制按钮态切换 + 功能面板弹窗回归测试（批7 缺陷 A/B 红转绿）。

取证来源：test_output/rte12_gui_acceptance.py --auto 两轮复跑（2026-12-03）。
缺陷A：_open_function_popup 尾部误调 _load_rule_listbox，而 rule_listbox 仅在
  _open_personality_popup(:838) 创建 → 打开功能面板即 AttributeError（两轮 traceback 实证）。
缺陷B：_init_button_refs/_set_control_buttons 仅遍历 right_top_frame 直接子级找
  「🛠️ 生成控制」，实际嵌套 right_top_frame(:427) > panel(:473) > ctrl_frame(:486)
  → 找不到按钮静默 return，按钮态切换失效（行为证据 pause_disabled=False）。
"""
import pytest
import tkinter as tk

from core.gui import CompleteAssistantGUI


@pytest.fixture(scope="module")
def tk_root():
    """进程内唯一 tk.Tk()：Windows 上同进程反复 create/destroy 多个 Tk() 会触发
    Tcl 二次初始化 bug（can't find tk.tcl / button.tcl），故共享 module 级 root 避免。
    各测试用 tk.Toplevel(tk_root) 作隔离容器，销毁 Toplevel 不销毁共享 root。"""
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()


def _bare_gui(root):
    """裸实例：绕过重量级 __init__（AIController 等），只挂被测方法所需属性。"""
    gui = CompleteAssistantGUI.__new__(CompleteAssistantGUI)
    gui.root = root
    return gui


def _build_nested_controls(root):
    """按生产嵌套结构造按钮树：right_top_frame > panel > ctrl_frame > 3 按钮。"""
    right_top_frame = tk.Frame(root)
    panel = tk.Frame(right_top_frame)
    panel.pack()
    ctrl_frame = tk.LabelFrame(panel, text="🛠️ 生成控制")
    ctrl_frame.pack()
    pause = tk.Button(ctrl_frame, text="⏸️ 暂停")
    resume = tk.Button(ctrl_frame, text="▶️ 继续")
    stop = tk.Button(ctrl_frame, text="⏹️ 停止")
    for btn in (pause, resume, stop):
        btn.pack()
    return right_top_frame, pause, resume, stop


def test_set_control_buttons_discovers_nested_control_frame(tk_root):
    """缺陷B：嵌套在 panel 下的生成控制按钮必须被找到并按状态切换可点态。"""
    root = tk.Toplevel(tk_root)
    try:
        gui = _bare_gui(root)
        gui.right_top_frame, pause, resume, stop = _build_nested_controls(root)
        # 不预置 _btn_* 引用——被测点是按钮发现链路本身
        assert not hasattr(gui, "_btn_pause")

        gui._set_control_buttons("paused")
        assert str(pause.cget("state")) == "disabled", "paused 态下暂停钮应禁用"
        assert str(resume.cget("state")) == "normal", "paused 态下继续钮应可点"
        assert str(stop.cget("state")) == "normal", "paused 态下停止钮应可点"

        gui._set_control_buttons("running")
        assert str(pause.cget("state")) == "normal", "running 态下暂停钮应可点"
        assert str(stop.cget("state")) == "normal", "running 态下停止钮应可点"

        gui._set_control_buttons("stopped")
        assert str(pause.cget("state")) == "normal", "stopped 态下暂停钮应可点"
        assert str(resume.cget("state")) == "normal", "stopped 态下继续钮应可点"
        assert str(stop.cget("state")) == "normal", "stopped 态下停止钮应可点"
    finally:
        root.destroy()


def test_open_function_popup_without_rule_listbox_does_not_crash(tk_root):
    """缺陷A：功能面板弹窗无 rule_listbox（属人格弹窗私有）时不得崩溃，
    且弹窗必须真实创建（标题含「功能面板」）。"""
    root = tk.Toplevel(tk_root)
    try:
        gui = _bare_gui(root)
        # 桩掉插件/宏刷新（依赖 PluginManager/MacroRecorder，非被测点）
        gui.refresh_plugins = lambda: None
        gui.refresh_macros = lambda: None
        # 故意不创建 rule_listbox：回归防线——若误调 _load_rule_listbox 会即刻 AttributeError
        assert not hasattr(gui, "rule_listbox")

        gui._open_function_popup()

        tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
        assert any("功能面板" in str(t.title()) for t in tops), "功能面板弹窗应创建"
    finally:
        root.destroy()
