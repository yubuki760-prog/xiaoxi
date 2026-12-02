"""红相测试：core/ai_self_upgrade_engine.py #2 —— _git_snapshot except 直呼可空 log_callback。

问题概述：_git_snapshot 的 except 块（1773-1777 行）在 git 不可用时直接调用
self.log_callback(..., level="DEBUG")。而 __init__ 采用 keep-None 契约：
adapt_log_callback(None) 返回 None（core/log_compat.py:90-98），未传回调时
log_callback 即为 None → 直呼抛 TypeError，吞掉原始 FileNotFoundError，
"git 不可用时静默降级"预期失效。

红相断言：monkeypatch 使 subprocess.run 抛 FileNotFoundError（模拟 git 缺失），
构造 log_callback=None 的引擎，断言 _git_snapshot 正常返回不抛异常
（TypeError 即问题）。
"""
import tempfile
from pathlib import Path

import pytest

from core.ai_self_upgrade_engine import AISelfUpgradeEngine


def test_git_snapshot_degrades_silently_when_git_missing_and_no_callback(monkeypatch):
    git_calls = []

    def boom(*args, **kwargs):
        git_calls.append(args)
        raise FileNotFoundError("[WinError 2] 系统找不到指定的文件。")

    monkeypatch.setattr("core.ai_self_upgrade_engine.subprocess.run", boom)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / "sample.txt"
        target.write_text("hello\n", encoding="utf-8")

        # keep-None 契约：不传 log_callback → self.log_callback 为 None
        engine = AISelfUpgradeEngine(project_root=root)

        # 问题本身：except 块 1777 行直呼 None → TypeError。
        # 断言不抛异常（TypeError）即证明已修复。
        engine._git_snapshot(str(target))
        # 真实断言（空壳治理）：git 必须被实际发起过调用——
        # 否则用例可能因前置条件未触发而"假通过"，红相失去意义。
        assert git_calls, "subprocess.run 必须被实际调用（降级路径必须真实触发）"
