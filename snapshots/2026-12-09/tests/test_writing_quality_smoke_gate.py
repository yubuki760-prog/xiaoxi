"""将 tools/smoke_test_writing_quality.py 的质量门禁冒烟纳入 pytest/总闸。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_SMOKE = _ROOT / "tools" / "smoke_test_writing_quality.py"
_spec = importlib.util.spec_from_file_location("smoke_test_writing_quality_gate", _SMOKE)
assert _spec
assert _spec.loader
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

_LOADER = unittest.TestLoader()
_CASES: list[tuple[type[unittest.TestCase], str]] = []
for _name in dir(_module):
    _obj = getattr(_module, _name)
    if isinstance(_obj, type) and issubclass(_obj, unittest.TestCase) and _obj is not unittest.TestCase:
        _CASES.extend((_obj, _method) for _method in _LOADER.getTestCaseNames(_obj))


@pytest.mark.parametrize(
    ("case_cls", "method_name"), _CASES,
    ids=[f"{cls.__name__}.{name}" for cls, name in _CASES],
)
def test_writing_quality_smoke_case(case_cls: type[unittest.TestCase], method_name: str) -> None:
    case = case_cls(method_name)
    result = unittest.TestResult()
    case.run(result)
    if result.wasSuccessful():
        assert result.testsRun == 1
        return
    details = []
    for _test, traceback in result.failures + result.errors:
        details.append(traceback)
    raise AssertionError("\n".join(details) or "写作质量冒烟失败")
