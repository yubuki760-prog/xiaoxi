#!/usr/bin/env python3
"""跨模块重复定义扫描器（compat_toolset 扩展 · 工具8）。

病根史：ai_controller 曾出现「同名重复定义死代码」（见
backup_files/latest_backup/handover_cleanup_20261011/修复交接报告_同名重复定义
死代码治理.md）——同文件内后定义覆盖先定义，先定义者成死代码且无任何告警。
本工具把该病灶变成秒级可扫红线：
  A 文件内同名重复定义（真 bug：前者被覆盖=死代码，exit 1；
    typing.overload 组=桩+末位唯一实现体，属语言语义不算红）
  B core 平铺命名空间跨文件同名公开符号（混淆/误 import 风险，INFO）

用法：
    python tools/dup_symbols.py            # 扫 core/
    python tools/dup_symbols.py --all      # 连 launcher/ 一起
"""
from __future__ import annotations

import ast
import io
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ROOTS = {"core": PROJECT_ROOT / "core", "launcher": PROJECT_ROOT / "launcher"}
TOP_INFO = 20


def _is_overload_stub(node) -> bool:
    """判断是否 typing.overload 类型桩（@overload / @typing.overload / @t.overload）。"""
    for dec in getattr(node, "decorator_list", []) or []:
        text = ast.unparse(dec)
        if text == "overload" or text.endswith(".overload"):
            return True
    return False


def _top_defs(path: Path) -> list[tuple[str, int, str, bool]]:
    """文件顶层 def/class 列表 [(名, 行号, 种类, 是否 overload 桩)]；解析失败返回 []。"""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    out = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            out.append((node.name, node.lineno, "class", False))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((node.name, node.lineno, "def", _is_overload_stub(node)))
    return out


def _iter_files(which: list[str]) -> list[Path]:
    files: list[Path] = []
    for key in which:
        root = ROOTS[key]
        if root.is_dir():
            files.extend(sorted(root.rglob("*.py")))
    return files


def _is_overload_legal(entries: list[tuple[int, str, bool]]) -> bool:
    """typing.overload 组合法（PEP 484）：≥1 桩 + 恰好一个实现体且实现体在最后；
    桩在实现体之后会真遮蔽实现 = 仍报红。"""
    stubs = [e for e in entries if e[2]]
    impls = [e for e in entries if not e[2]]
    return bool(stubs) and len(impls) == 1 and impls[0][0] == max(e[0] for e in entries)


def _within_file_dups(files: list[Path]) -> list[tuple[Path, str, int, int, str]]:
    dups = []
    for f in files:
        seen: dict[str, list[tuple[int, str, bool]]] = {}
        for name, line, kind, is_ol in _top_defs(f):
            seen.setdefault(name, []).append((line, kind, is_ol))
        for name, entries in seen.items():
            if len(entries) <= 1:
                continue
            if _is_overload_legal(entries):
                continue
            first, second = entries[0], entries[1]
            dups.append((f, name, first[0], second[0], second[1]))
    return dups


def _cross_file_public(files: list[Path]) -> dict[str, list[str]]:
    where: dict[str, list[str]] = defaultdict(list)
    for f in files:
        rel = str(f.relative_to(PROJECT_ROOT))
        for name, _line, _kind, _is_ol in _top_defs(f):
            if not name.startswith("_"):
                where[name].append(rel)
    return {n: fs for n, fs in where.items() if len(fs) > 1}


def _report_within(dups) -> None:
    if not dups:
        print("✓ 文件内无同名重复定义")
        return
    print(f"✗ 文件内同名重复定义 {len(dups)} 处（后定义覆盖先定义=死代码，必修）：")
    for f, name, l1, l2, kind in dups:
        print(f"  {f.relative_to(PROJECT_ROOT)}: {kind} `{name}` L{l1} 被 L{l2} 覆盖")


def _report_cross(cross: dict[str, list[str]]) -> None:
    if not cross:
        return
    print(f"ℹ 跨文件同名公开符号 {len(cross)} 个（混淆风险，重构时留意，Top{TOP_INFO}）：")
    ranked = sorted(cross.items(), key=lambda kv: -len(kv[1]))[:TOP_INFO]
    for name, fs in ranked:
        head = ", ".join(fs[:4])
        tail = "…" if len(fs) > 4 else ""
        print(f"  {name}: {len(fs)} 处 -> {head}{tail}")


def _configure_output() -> None:
    import contextlib
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")


def main(argv: list[str]) -> int:
    _configure_output()
    if "--help" in argv or "-h" in argv:
        print("用法: python tools/dup_symbols.py [--all]")
        print("检查文件内同名重复定义，并列出跨文件同名公开符号；--all 同时扫描 launcher/。")
        return 0
    which = ["core"] + (["launcher"] if "--all" in argv else [])
    files = _iter_files(which)
    dups = _within_file_dups(files)
    cross = _cross_file_public(files)
    print(f"扫描 {len(files)} 文件（{' + '.join(which)}）")
    _report_within(dups)
    _report_cross(cross)
    print("DUP-SYMBOLS-" + ("FAIL" if dups else "OK"))
    return 1 if dups else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
