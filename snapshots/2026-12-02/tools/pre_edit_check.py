#!/usr/bin/env python3
"""编辑前置守卫（compat_toolset_20261012 · 工具5）。

目的：消灭「Edit 报 EPERM / 锚点不匹配 → 重读 → 盲重试」循环。编辑任何
core/ 或受保护文件前先跑本工具，一次拿到：只读锁状态、锚点出现次数、
文件 sha256 与行数（与会话认知对账）。

强约束（AGENTS.md 索引规则）：对 core/、launcher/、tests/、test_50w/ 的
Edit/Write 之前必须跑本工具；exit!=0 时禁止直接编辑（先解锁/先重读）。

用法：
    python tools/pre_edit_check.py core/config.py
    python tools/pre_edit_check.py core/gui.py "def _check_ollama"
exit: 0=可编辑且锚点唯一  1=阻断（只读/锚点!=1/文件不存在）
"""
from __future__ import annotations

import hashlib
import stat
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _stat_readonly(target: Path) -> bool:
    return not target.stat().st_mode & stat.S_IWRITE


def _attrib_readonly(target: Path) -> bool:
    import ctypes
    attrs = ctypes.windll.kernel32.GetFileAttributesW(str(target))
    return attrs != -1 and bool(attrs & 1)


def _anchor_report(data: bytes, anchor: str) -> tuple[str, bool]:
    count = data.count(anchor.encode("utf-8"))
    suffix = "" if count == 1 else "  → 锚点不唯一/不存在，禁止盲编辑，先 Read 实际内容"
    return f"anchor_count: {count}{suffix}", count != 1


def _report_lines(target: Path, anchor: str | None) -> tuple[list[str], bool]:
    slash = str(target.relative_to(PROJECT_ROOT)).replace("\\", "/")
    readonly = _stat_readonly(target) or _attrib_readonly(target)
    data = target.read_bytes()
    lines = [f"file: {slash}"]
    if readonly:
        lines.append(f"readonly: True  → 解锁: chmod u+w {slash}"
                     "（attrib -R 反斜杠在 Git Bash 静默失败）")
    else:
        lines.append("readonly: False")
    n_lines = data.count(bytes([10])) + 1
    lines.append(f"sha256: {hashlib.sha256(data).hexdigest()[:12]}  lines: {n_lines}")
    blocked = readonly
    if anchor is not None:
        line, bad = _anchor_report(data, anchor)
        lines.append(line)
        blocked = blocked or bad
    return lines, blocked


def main(argv: list[str]) -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            _s.reconfigure(errors="replace")
    if not argv:
        print("用法: pre_edit_check.py <文件> [锚点字符串]")
        return 2
    target = PROJECT_ROOT / argv[0]
    anchor = argv[1] if len(argv) > 1 else None
    if not target.is_file():
        print(f"BLOCK 文件不存在: {argv[0]}")
        return 1
    lines, blocked = _report_lines(target, anchor)
    print("\n".join(lines))
    print("VERDICT: " + ("BLOCKED 先处理上述阻断项" if blocked else "OK 可编辑"))
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
