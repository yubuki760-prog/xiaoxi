"""PythonCodeGenerator 合法源码结构分析回归。"""

import pytest

from core.multi_language_code_generator import PythonCodeGenerator


@pytest.mark.parametrize(
    "content",
    [
        "",
        "def hello(name: str) -> str:\n    return name\n",
        "from dataclasses import dataclass\n@dataclass\nclass Item:\n    name: str\n",
        "class Outer:\n    def method(self):\n        return {'ok': True}\n",
    ],
)
def test_analyze_target_accepts_valid_python(content):
    result = PythonCodeGenerator().analyze_target("sample.py", content)

    assert result.language == "python"
    assert result.structure["total_lines"] >= 1
    assert result.style_hints.get("has_syntax_error") is not True


def test_analyze_target_reports_dataclass_text_flag():
    content = "from dataclasses import dataclass\n@dataclass\nclass Item:\n    pass\n"
    result = PythonCodeGenerator().analyze_target("sample.py", content)
    assert result.structure["has_dataclass"] is True


def test_analyze_target_accepts_plain_class_without_dataclass():
    result = PythonCodeGenerator().analyze_target("sample.py", "class Item:\n    pass\n")
    assert result.structure["has_dataclass"] is False


def test_analyze_target_keeps_syntax_error_early_return():
    result = PythonCodeGenerator().analyze_target("broken.py", "def broken(:\n")
    assert result.style_hints["has_syntax_error"] is True
    assert result.issues and "语法错误" in result.issues[0]
    assert "has_dataclass" not in result.structure
