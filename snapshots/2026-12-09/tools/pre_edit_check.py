#!/usr/bin/env python3
"""编辑前置守卫（compat_toolset_20261012 · 工具5）。

一次拿到只读锁、锚点次数、sha256、行数，并可选检查 session claim：
    python tools/pre_edit_check.py <文件> [锚点] [--session <id>]
无 --session 时旧行为不变；共享受保护资产始终严格检查。
exit: 0=可编辑 1=原守卫阻断/协调降级且共享资产 3=claim 冲突
      4=session/token 失效 8=决策权威冲突
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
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


def _load_sessionctl():
    path = Path(__file__).resolve().parent / "sessionctl.py"
    spec = importlib.util.spec_from_file_location("_pre_edit_sessionctl", path)
    if spec is None or spec.loader is None:
        message = "sessionctl 加载失败"
        raise RuntimeError(message)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _parse_option(argv: list[str], index: int, token: str) -> tuple[str, str | int, int]:
    if token == "--session":  # nosec B105 - CLI 开关名，非密码
        index += 1
        if index >= len(argv):
            msg = "--session 缺少 session_id"
            raise ValueError(msg)
        return "session", argv[index], index
    if token.startswith("--session="):
        return "session", token.split("=", 1)[1], index
    if token in {"--symbol", "--region", "--line"}:  # nosec B105 - CLI 开关名，非密码
        index += 1
        if index >= len(argv):
            msg = f"{token} 缺少值"
            raise ValueError(msg)
        is_line = token == "--line"  # nosec B105 - CLI 开关名，不是口令
        value: str | int = int(argv[index]) if is_line else argv[index]
        return ("line" if is_line else "region"), value, index
    if token.startswith(("--symbol=", "--region=")):
        return "region", token.split("=", 1)[1], index
    if token.startswith("--line="):
        return "line", int(token.split("=", 1)[1]), index
    return "positional", token, index


def _parse_args(argv: list[str]) -> tuple[list[str], str | None, str | None, str, int]:
    positional: list[str] = []
    session_id = None
    region = ""
    line = 0
    index = 0
    while index < len(argv):
        kind, value, index = _parse_option(argv, index, argv[index])
        if kind == "session":
            session_id = str(value)
        elif kind == "region":
            region = str(value)
        elif kind == "line":
            line = int(value)
        else:
            positional.append(str(value))
        index += 1
    if session_id == "":
        message = "--session 不能为空"
        raise ValueError(message)
    return positional, session_id, None, region, line


def _session_decision(rel: str, session_id: str | None, region: str = "") -> tuple[dict | None, int | None]:
    ctl = None
    try:
        ctl = _load_sessionctl()
        shared = ctl.ControlStore.is_shared_asset(rel)
        if not session_id and not shared:
            return {"lines": ["SESSION-CHECK-NOT-REQUESTED: 未传 --session；普通文件保持旧行为"],
                    "not_checked": True}, None
        store = ctl.ControlStore(project_root=PROJECT_ROOT)
        return store.check_pre_edit(rel, session_id, region=region), None
    except Exception as exc:
        error_code = getattr(exc, "code", None)
        if error_code == 4 and session_id:
            print(f"SESSION-CHECK-ERROR: {exc}")
            print(f"NEXT: {getattr(exc, 'next_action', '运行 sessionctl status 确认会话')}")
            return None, 4
        shared = False
        with contextlib.suppress(Exception):
            shared = ctl.ControlStore.is_shared_asset(rel) if ctl is not None else False
        print(f"SESSION-CHECK-DEGRADED: {type(exc).__name__}: {exc}")
        print("NEXT: 明示会话检查未执行；普通文件可人工核对 claims/hash，共享资产先由 Ω 恢复协调工具")
        if shared:
            print("VERDICT: BLOCKED 共享资产协调检查不可用")
            return None, 1
        print("VERDICT: OK 原文件守卫通过；会话检查降级，不等于 claim 已验证")
        return None, 0


def _target_and_anchor(args: list[str]) -> tuple[Path | None, str | None, int | None]:
    if not args:
        print("用法: pre_edit_check.py <文件> [锚点字符串] [--session <id>]")
        return None, None, 2
    target = PROJECT_ROOT / args[0]
    anchor = args[1] if len(args) > 1 else None
    if len(args) > 2:
        print("FAIL 多余位置参数；锚点只允许一个，session 使用 --session")
        return None, None, 2
    if not target.is_file():
        print(f"BLOCK 文件不存在: {args[0]}")
        return None, None, 1
    return target, anchor, None


def _resolve_python_region(target: Path, region: str, line: int) -> tuple[str, int | None]:
    if not (region or line) or target.suffix != ".py":
        return region, None
    from code_region_index import resolve_region

    try:
        resolved = resolve_region(target, region, line)
    except (OSError, SyntaxError, ValueError) as exc:
        print(f"VERDICT: BLOCKED 区域解析失败: {exc}")
        return region, 1
    print(f"region: {resolved.qualified_name} lines={resolved.start_line}-{resolved.end_line}")
    return resolved.qualified_name, None


def _configure_output() -> None:
    """尽力把 stdout/stderr 切到容错编码，避免中文路径在控制台中断。"""
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")


def main(argv: list[str]) -> int:
    _configure_output()
    if "--help" in argv or "-h" in argv:
        print("用法: pre_edit_check.py <文件> [锚点字符串] [--session <id>]")
        print("选项: --symbol/--region/--line 指定代码区域；--session 校验会话认领")
        return 0
    try:
        args, session_id, _, region, line = _parse_args(argv)
    except ValueError as exc:
        print(f"FAIL {exc}")
        print("用法: pre_edit_check.py <文件> [锚点字符串] [--session <id>]")
        return 2
    target, anchor, target_exit = _target_and_anchor(args)
    if target_exit is not None:
        return target_exit
    if target is None:
        return 1
    lines, blocked = _report_lines(target, anchor)
    print("\n".join(lines))
    if blocked:
        print("VERDICT: BLOCKED 先处理上述只读/锚点阻断项")
        return 1

    rel = str(target.relative_to(PROJECT_ROOT)).replace("\\", "/")
    region, region_exit = _resolve_python_region(target, region, line)
    if region_exit is not None:
        return region_exit
    decision, early_exit = _session_decision(rel, session_id, region)
    if early_exit is not None:
        return early_exit
    assert decision is not None
    return _print_session_verdict(decision, session_id)


def _print_session_verdict(decision: dict, session_id: str | None) -> int:
    for line in decision.get("lines", []):
        print(line)
    if decision.get("blocked"):
        print(f"NEXT: {decision.get('next_action', '先重读并协调')}")
        print("VERDICT: BLOCKED 会话/权威检查未通过")
        return int(decision.get("exit_code", 3))
    if decision.get("not_checked"):
        print("SESSION-CHECK-NOT-REQUESTED: 未传 --session；普通文件保持旧行为")
    print("VERDICT: OK 可编辑" + ("（含会话检查）" if session_id else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
