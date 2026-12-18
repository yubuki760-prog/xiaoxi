"""可选状态存储导入失败时，异常处理自身不能因错误类未绑定而崩溃。"""

from __future__ import annotations

import builtins
import sys

from core.context_builder import ContextBuilder


def test_chapter_store_import_error_is_contained(monkeypatch, tmp_path):
    builder = ContextBuilder.__new__(ContextBuilder)
    real_import = builtins.__import__

    def failing_import(name, *args, **kwargs):
        if name == "core.chapter_state_store":
            raise ImportError("state store unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", failing_import)
    monkeypatch.delitem(sys.modules, "core.chapter_state_store", raising=False)

    context = {}
    builder._cbc_attach_previous_accepted_style(2, str(tmp_path), context)

    assert "style_anchor" not in context
