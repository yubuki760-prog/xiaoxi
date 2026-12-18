"""tests_for_changes 最小集选择回归（GI-20261217-013028）。

未入图路径种子（如 tools/*.py）不得因 stem 取成扩展名 "py" 而误选全部测试。
"""
from __future__ import annotations

import importlib


def _tool():
    return importlib.import_module("tools.tests_for_changes")


def test_unmapped_tools_path_stem_py_selects_all_is_fixed():
    """GI-20261217-013028：tools 未入图路径 stem 得 "py" 不得全选。"""
    tool = _tool()
    affected = ["tools/xiaoxi_chart.py", "tools/tests_for_changes.py"]
    test_refs = {
        "tests/test_aaa.py": ["core.config"],
        "tests/test_bbb.py": ["core.engine"],
        "tests/test_xiaoxi_chart_cli.py": ["core.other"],
        "tests/test_tests_for_changes_minset.py": ["core.other"],
    }
    tests = tool._select_tests(affected, test_refs, {"core.config", "core.engine"})
    assert tests == [
        "tests/test_tests_for_changes_minset.py",
        "tests/test_xiaoxi_chart_cli.py",
    ], f"只按 stem 模糊命中，不得全选：{tests}"


def test_module_seed_direct_mapping_still_works():
    tool = _tool()
    affected = ["core.config"]
    test_refs = {
        "tests/test_aaa.py": ["core.config"],
        "tests/test_bbb.py": ["core.engine"],
    }
    tests = tool._select_tests(affected, test_refs, {"core.config", "core.engine"})
    assert tests == ["tests/test_aaa.py"], f"模块直接映射不受影响：{tests}"


def test_generic_extension_stem_never_selects_everything():
    tool = _tool()
    affected = ["tools/py.py"]
    test_refs = {
        "tests/test_aaa.py": ["core.config"],
        "tests/test_b.py": ["core.b"],
    }
    tests = tool._select_tests(affected, test_refs, {"core.config", "core.b"})
    assert tests == [], f"泛化 stem 不得命中任何测试：{tests}"
