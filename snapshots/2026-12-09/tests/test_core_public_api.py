"""core 包公开 API 自洽性回归测试（P0-2 修复验证）。

背景：`core/__init__.py` 的 `_LAZY_IMPORT_MAP` / `__getattr__` / `__dir__` / `__all__`
四者必须自洽。历史缺陷：
1. `__all__` 含 43 个子模块名（小写），但 `__getattr__` 只有符号分支，
   导致 `from core import *` 与 `getattr(core, <模块名>)` 触发 AttributeError。
2. `_LAZY_IMPORT_MAP` 存在 24 条坏链（1 个缺失模块 + 23 个不存在的属性）。

本测试锁定三类不变量：
- `__all__` 中每个名字都可解析（模块或符号）；
- `_LAZY_IMPORT_MAP` 每个条目模块存在且属性存在；
- `from core import *` 不抛异常，且 `dir(core)` 覆盖 `__all__`。
"""

from __future__ import annotations

import importlib
import importlib.util

import pytest

import core


def test_all_names_are_resolvable():
    """__all__ 中每个名字都必须能 getattr 解析（模块名走懒加载分支）。"""
    unresolved = []
    for name in core.__all__:
        try:
            getattr(core, name)
        except AttributeError:
            unresolved.append(name)
    assert not unresolved, f"__all__ 含不可解析名字: {unresolved}"


def test_lazy_import_map_entries_are_valid():
    """_LAZY_IMPORT_MAP 每个条目：模块可导入且属性存在（零坏链）。"""
    broken = []
    for name, (module_path, attr_name) in core._LAZY_IMPORT_MAP.items():
        try:
            mod = importlib.import_module(module_path)
        except Exception as exc:  # noqa: BLE001 - 测试需收集全部坏链
            broken.append(f"{name}: 模块 {module_path} 导入失败 ({exc})")
            continue
        if not hasattr(mod, attr_name):
            broken.append(f"{name}: {module_path} 缺少属性 {attr_name}")
    assert not broken, f"_LAZY_IMPORT_MAP 存在坏链: {broken}"


def test_star_import_does_not_crash():
    """from core import * 必须成功（__all__ 与 __getattr__ 自洽）。"""
    namespace: dict = {}
    exec("from core import *", namespace)  # noqa: S102 - 测试 star-import 行为本身
    assert "config" in namespace
    assert "EventBus" in namespace


def test_dir_covers_all_public_names():
    """dir(core) 必须覆盖 __all__ 全部名字（懒加载符号 + 子模块名）。"""
    listed = set(dir(core))
    missing = [name for name in core.__all__ if name not in listed]
    assert not missing, f"dir(core) 缺少 __all__ 名字: {missing}"


def test_unknown_attribute_raises_attribute_error():
    """未知名字必须仍抛 AttributeError（懒加载分支不得吞掉真实缺失）。"""
    with pytest.raises(AttributeError):
        getattr(core, "this_symbol_does_not_exist_anywhere")
