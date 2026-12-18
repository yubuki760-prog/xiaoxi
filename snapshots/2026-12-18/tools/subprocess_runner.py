"""有界子进程执行：超时强杀进程树 + 限时排水，杜绝 Windows 管道句柄悬挂。

背景（GI-20261217-023318-15031a）：`subprocess.run(timeout=T)` 超时后只杀直接
子进程；孙进程继承 stdout/stderr 管道句柄时，随后的输出收集会无限阻塞——
pydeps 阶段 2 根 × 900s = 30min 理论上限却跑满 68min 即此机制。

契约与 `subprocess.run(capture_output=True, text=True, timeout=T)` 对齐：
正常返回 `subprocess.CompletedProcess`；超时抛 `subprocess.TimeoutExpired`。

仅使用标准库。
"""
from __future__ import annotations

import os
import subprocess

# 超时强杀后的排水宽限期：孙进程已被树杀时输出立即 EOF；
# 仍超时 = 有进程漏网持句柄，放弃排水（显式失败路径，不伪装正常）。
DRAIN_GRACE_SECONDS = 5.0


def _kill_tree(proc: subprocess.Popen) -> None:
    """强杀整个进程树（Windows taskkill /T；POSIX 退化为 kill 单进程）。"""
    if os.name == "nt":
        subprocess.run(  # nosec B603 B607 —— 固定 Windows 系统工具 taskkill，无 shell、无 PATH 依赖风险接受
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return
    proc.kill()  # POSIX 退化路径：无树杀（本项目仅 Windows 运行）


def run_bounded(
    cmd: list[str], *, timeout: float, cwd: str | None = None,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    """执行命令；超时则树杀 + 限时排水后抛 `subprocess.TimeoutExpired`。"""
    env = None
    if env_extra:
        env = dict(os.environ)
        env.update(env_extra)
    proc = subprocess.Popen(  # nosec B603 —— 扫描器执行工具列表参数，无 shell
        cmd, cwd=cwd, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            out, err = proc.communicate(timeout=DRAIN_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            # 孙进程漏网仍持管道句柄：放弃排水，保证超时有界返回。
            proc.kill()
            out, err = "", ""
        raise subprocess.TimeoutExpired(
            cmd, timeout, output=out, stderr=err) from None
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
