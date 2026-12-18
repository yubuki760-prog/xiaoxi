# -*- coding: utf-8 -*-
"""50w OUT-05 修复③a —— reasoning_logs 目录隔离泄漏回归（RED 先行）

缺陷（probe_out_50w.py:278/:294 坐实）：
  reconciliation_engine.py / reasoning_engine.py / thought_engine.py 三处
  用 os.path.dirname(os.path.dirname(__file__)) 硬编码源码根拼 reasoning_logs，
  无视 core.paths.REASONING_LOGS_DIR（= BASE_DIR/"reasoning_logs"，
  BASE_DIR 服从 XIAOXI_PROJECT_ROOT 隔离 env，见 core/paths.py:37-48/:75）。
  后果：测试/探针设 XIAOXI_PROJECT_ROOT=ISO 隔离目录后，大纲确认对账账本
  (outline_confirmations.jsonl) 仍落真实源码根 → 隔离泄漏（ENV-03 契约破坏）。

契约：三引擎 reasoning_log_dir 必须走 core.paths.REASONING_LOGS_DIR 单源
  （模块属性访问，随隔离 env/打桩生效），禁止 __file__ 硬编码。
红线（tests/conftest.py）：禁 skip/xfail、禁外网、落盘走 tmp_path。
"""
from pathlib import Path

import core.paths as xiaoxi_paths
from core.reconciliation_engine import ReconciliationEngine
from core.reasoning_engine import ReasoningEngine
from core.thought_engine import ThoughtEngine


def _point_paths_to_tmp(monkeypatch, tmp_path):
    """把 core.paths.REASONING_LOGS_DIR 单源指到 tmp（模拟隔离 env 生效）。"""
    target = tmp_path / "reasoning_logs"
    monkeypatch.setattr(xiaoxi_paths, "REASONING_LOGS_DIR", target)
    return target


def test_reconciliation_engine_dir_follows_paths_source(monkeypatch, tmp_path):
    """ReconciliationEngine.reasoning_log_dir 必须等于 paths 单源（随隔离重定向）。"""
    target = _point_paths_to_tmp(monkeypatch, tmp_path)
    eng = ReconciliationEngine()
    assert Path(eng.reasoning_log_dir).resolve() == target.resolve(), (
        f"reconciliation_engine 日志目录必须走 core.paths.REASONING_LOGS_DIR 单源，"
        f"实得 {eng.reasoning_log_dir!r}，期望 {str(target)!r}"
    )
    # 账本真实落盘点也必须随单源走（写入方契约）
    eng.record_outline_confirmation("task_iso_001")
    assert (target / "outline_confirmations.jsonl").exists(), "账本应落隔离单源目录"


def test_reasoning_engine_dir_follows_paths_source(monkeypatch, tmp_path):
    """ReasoningEngine.reasoning_log_dir 必须等于 paths 单源（随隔离重定向）。"""
    target = _point_paths_to_tmp(monkeypatch, tmp_path)
    eng = ReasoningEngine()
    assert Path(eng.reasoning_log_dir).resolve() == target.resolve(), (
        f"reasoning_engine 日志目录必须走 core.paths.REASONING_LOGS_DIR 单源，"
        f"实得 {eng.reasoning_log_dir!r}，期望 {str(target)!r}"
    )


def test_thought_engine_dir_follows_paths_source(monkeypatch, tmp_path):
    """ThoughtEngine.reasoning_log_dir = 单源/thoughts 子目录（随隔离重定向）。"""
    target = _point_paths_to_tmp(monkeypatch, tmp_path)
    eng = ThoughtEngine()
    expected = (target / ThoughtEngine.THOUGHT_LOG_SUBDIR).resolve()
    assert Path(eng.reasoning_log_dir).resolve() == expected, (
        f"thought_engine 日志目录必须走 core.paths.REASONING_LOGS_DIR/thoughts 单源，"
        f"实得 {eng.reasoning_log_dir!r}，期望 {str(expected)!r}"
    )
