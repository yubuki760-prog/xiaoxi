"""fix_ai_generated_code 不得把合法嵌套 if/else 修成 IndentationError。"""
from __future__ import annotations

from core.code_executor import fix_ai_generated_code


def _compile_and_run(source: str, function: str, *args):
    repaired = fix_ai_generated_code(source)
    compile(repaired, "<repaired>", "exec")
    namespace: dict = {}
    exec(repaired, namespace)  # nosec B102 - 测试输入为固定算术函数，无外部输入
    return namespace[function](*args)


def test_nested_if_else_is_repaired_by_matching_owning_if():
    source = (
        "def choose(value):\n"
        "if value:\n"
        "if value > 1:\n"
        "return 2\n"
        "else:\n"
        "return 1\n"
        "else:\n"
        "return 0\n"
    )

    assert _compile_and_run(source, "choose", 2) == 2
    assert _compile_and_run(source, "choose", 1) == 1
    assert _compile_and_run(source, "choose", 0) == 0


def test_valid_source_is_returned_unchanged():
    source = "def add(a, b):\n    result = a + b\n    return result\n"
    assert fix_ai_generated_code(source) == source


def test_nested_try_except_finally_keeps_handler_alignment():
    source = (
        "def parse():\n"
        "try:\n"
        "if True:\n"
        "raise ValueError('x')\n"
        "except ValueError:\n"
        "return 1\n"
        "finally:\n"
        "pass\n"
    )
    assert _compile_and_run(source, "parse") == 1
