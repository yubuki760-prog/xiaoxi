# -*- coding: utf-8 -*-
"""
设定卡片处理器断链（红相目标）

断点（chapter_generator._ensure_card_processor）双层契约错名：
  1. 探测 controller 属性 'setting_unified_repository'（模块名误当属性名），
     真实属性是 ai_controller.setting_repo（ai_controller.py:1952 注入）→
     守卫恒 False → 卡片使用记录处理器恒 None，回路饿死。
  2. 构造参数 unified_repo=/task_plan= 为臆造参数，真实契约是
     SettingCardProcessor(project_dir, log_callback=...)
     （setting_card_manager.py:362 同款用法）→ 即使守卫修活也会 TypeError。

project_dir 范式（chapter_generator 通用）：task_plan["project_dir"]
"""
import inspect
from pathlib import Path

import core.chapter_generator as cg
from core.setting_card_processor import SettingCardProcessor


class _FakeController:
    """只暴露真实契约属性 setting_repo 的控制器替身"""

    def __init__(self, repo):
        self.setting_repo = repo  # 真实属性名


def _generator(controller, tmp_path):
    gen = cg.ChapterGenerator.__new__(cg.ChapterGenerator)
    gen._card_processor = None
    gen._ai_controller_ref = controller
    gen._log = lambda *a, **kw: None
    return gen


def test_card_processor_uses_real_controller_attribute(tmp_path):
    """必须从真实属性 setting_repo 拿到 SUR 并成功建处理器"""
    controller = _FakeController(repo=object())
    gen = _generator(controller, tmp_path)

    proc = gen._ensure_card_processor({"project_dir": str(tmp_path)})

    assert proc is not None, \
        "controller 暴露真实属性 setting_repo 时必须建成处理器（错名守卫饿死回路）"
    assert isinstance(proc, SettingCardProcessor)


def test_card_processor_constructed_with_project_dir_contract(tmp_path):
    """构造必须走真实契约参数 project_dir（禁臆造 unified_repo/task_plan）"""
    controller = _FakeController(repo=object())
    gen = _generator(controller, tmp_path)

    proc = gen._ensure_card_processor({"project_dir": str(tmp_path)})

    assert proc is not None
    assert Path(proc.project_dir).resolve() == tmp_path.resolve(), \
        "处理器必须绑定 task_plan 的项目目录"


def test_card_processor_cached_on_second_call(tmp_path):
    """懒加载语义保持：二次调用复用同一实例"""
    controller = _FakeController(repo=object())
    gen = _generator(controller, tmp_path)
    plan = {"project_dir": str(tmp_path)}

    first = gen._ensure_card_processor(plan)
    second = gen._ensure_card_processor(plan)

    assert first is not None and first is second


def test_generator_source_has_no_invented_contract_names():
    """源码级护栏：禁再次出现臆造属性/参数名"""
    src = inspect.getsource(cg)
    assert "setting_unified_repository'" not in src \
        and 'setting_unified_repository"' not in src, \
        "禁把模块名 setting_unified_repository 当 controller 属性探测"
    assert "unified_repo=" not in src, \
        "禁臆造 SettingCardProcessor 构造参数 unified_repo"
