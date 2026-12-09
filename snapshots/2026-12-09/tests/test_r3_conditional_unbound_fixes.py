# -*- coding: utf-8 -*-
"""R3 条件赋值族真未绑定修复回归（RED→GREEN 取证配套）。

覆盖 4 个真缺陷（pyright/pyrefly「possibly unbound」定位，逐一实证可崩路径）：
1. core/config.py split_and_merge_call：max_continuations<=0 时循环体不执行，
   return 处 `i + 1` 引用未绑定的 `i` → UnboundLocalError（第908行）。
2. core/file_backup.py create_backup：内层 `except Exception as e` 结束时按语言
   语义 `del e`，外层 except 续行 L94/95 引用 `e` → NameError，原始备份失败原因被
   NameError 掩盖。
3. core/context_builder.py _kr_research_inject：`_kri_locate_outline` 抛异常时
   return 处 `task_plan` 未绑定 → NameError 直接穿透给调用方。
4. core/outline_manager.py _gho_trad_supplement_chapters：`supplement` 仅在
   raw_content 为 list/dict/str 时绑定——① content=None 首轮即 NameError 被
   except 静默吞掉；② 重试轮间 supplement 残留上一轮值 → 重复追加同批章节。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class _StubOutlineSelf:
    def _log(self, msg, level="INFO"):
        pass

    def _extract_json_from_llm(self, text):
        return None


def test_split_and_merge_continuation_zero_returns_zero_continuations():
    from core.config import split_and_merge_call

    result = split_and_merge_call(
        [{"role": "user", "content": "hi"}],
        split_strategy="continuation",
        max_continuations=0,
    )
    assert result["continuations"] == 0
    assert result["content"] == ""


def test_create_backup_cleanup_failure_reports_original_error(tmp_path, monkeypatch):
    import core.file_backup as fb

    monkeypatch.setattr(fb, "KNOWLEDGE_BASE_DIR", str(tmp_path))
    src = tmp_path / "target.txt"
    src.write_text("hello", encoding="utf-8")

    mgr = fb.FileBackupManager()

    def _raise_hash(*_a, **_k):
        raise RuntimeError("hash boom")

    def _raise_remove(*_a, **_k):
        raise OSError("remove boom")

    monkeypatch.setattr(mgr, "_calculate_file_hash", _raise_hash)
    monkeypatch.setattr(os, "remove", _raise_remove)

    result = mgr.create_backup(str(src), reason="test")
    assert result["success"] is False
    assert "hash boom" in result.get("error", ""), (
        f"原始失败原因应可见，实际 result={result!r}"
    )


def test_kr_research_inject_outline_error_returns_gracefully():
    from core.context_builder import ContextBuilder

    class _Stub:
        def _kri_locate_outline(self, *_a, **_k):
            raise RuntimeError("locate boom")

        def _kri_load_task_plan(self, *_a, **_k):
            return {}

        def _log(self, msg, level="INFO"):
            pass

    ctx, injected, task_plan = ContextBuilder._kr_research_inject(
        _Stub(), "task-1", 1, {}, "ctx"
    )
    assert ctx == "ctx"
    assert injected is False
    assert task_plan is None


def test_supplement_retry_no_stale_duplicate(monkeypatch):
    from core.outline_manager import OutlineManager
    import core.llm_utils as llm_utils

    responses = [
        {"success": True, "content": [{"chapter_num": 5, "title": "t"}]},
        {"success": True, "content": None},
    ]

    def fake_llm_call(**_k):
        return responses.pop(0)

    monkeypatch.setattr(llm_utils, "llm_call", fake_llm_call)

    all_chapters: list = []
    OutlineManager._gho_trad_supplement_chapters(
        _StubOutlineSelf(), all_chapters, 3, "T", "玄幻"
    )
    # 重试轮 content=None 不得复用上一轮 supplement 重复追加
    assert len(all_chapters) == 1, f"期望 1 章，实际 {len(all_chapters)}：{all_chapters!r}"


def test_supplement_none_first_iter_no_swallowed_nameerror(monkeypatch):
    from core import outline_manager as om
    import core.llm_utils as llm_utils

    monkeypatch.setattr(
        llm_utils, "llm_call", lambda **_k: {"success": True, "content": None}
    )
    swallowed: list = []
    monkeypatch.setattr(
        om, "log_suppressed_exception", lambda *a, **_k: swallowed.append(a)
    )

    all_chapters: list = []
    om.OutlineManager._gho_trad_supplement_chapters(
        _StubOutlineSelf(), all_chapters, 3, "T", "玄幻"
    )
    assert all_chapters == []
    assert swallowed == [], f"不应有被静默吞掉的 NameError，实际吞掉 {len(swallowed)} 次"
