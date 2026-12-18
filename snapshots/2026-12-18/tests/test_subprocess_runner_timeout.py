"""扫描器子进程执行超时必须有界返回，不得因孙进程持管道句柄挂死。"""
from __future__ import annotations

import subprocess
import sys
import time

from tools.subprocess_runner import run_bounded

# 假工具：拉起孙进程继承 stdout/stderr 管道句柄后自身长睡。
# 旧实现超时后只杀直接子进程，孙进程持句柄导致排水无限阻塞（GI-15031a 根因）。
_HOLD_PIPES = (
    "import subprocess, sys, time;"
    "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)']);"
    "time.sleep(120)"
)


def test_timeout_bounded_even_if_grandchild_holds_pipe():
    start = time.monotonic()
    try:
        run_bounded([sys.executable, "-c", _HOLD_PIPES], timeout=2)
    except subprocess.TimeoutExpired:
        elapsed = time.monotonic() - start
        assert elapsed < 2 + 20, f"超时未有界返回: {elapsed:.1f}s"
    else:
        raise AssertionError("超时未抛 subprocess.TimeoutExpired")


def test_normal_command_returns_completed_process():
    proc = run_bounded([sys.executable, "-c", "print('ok')"], timeout=60)
    assert proc.returncode == 0
    assert (proc.stdout or "").strip() == "ok"


def test_scanner_run_delegates_to_bounded_runner():
    from tools import code_quality_scan as scanner

    proc = scanner._run([sys.executable, "-c", "print('wired')"], timeout=60)
    assert "wired" in (proc.stdout or "")
