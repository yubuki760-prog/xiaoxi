"""知识库条目在文件末尾缺字段时，应报告可定位的校验错误。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_importer():
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "import_writing_techniques_eof", root / "tools" / "import_writing_techniques.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_incomplete_entry_at_eof_reports_line_without_unbound_local(tmp_path):
    path = tmp_path / "incomplete.md"
    path.write_text("### [开篇-01] 未完成条目\n- 内容：只有内容，没有等级\n", encoding="utf-8")
    module = _load_importer()

    with pytest.raises(ValueError, match=r"第 \d+ 行.*缺字段"):
        module.parse_knowledge_base(path)


def test_topic_only_file_at_eof_reports_validation_error(tmp_path):
    path = tmp_path / "topic_only.md"
    path.write_text("### [开篇-01] 只有标题\n", encoding="utf-8")
    module = _load_importer()

    with pytest.raises(ValueError, match="缺字段"):
        module.parse_knowledge_base(path)
