#!/usr/bin/env python3
"""模块卡 diff 视图（compat_toolset 扩展 · 工具12）——改动前后结构对比。

病根面：改一个 core 模块后，「新增/删除了哪些公开符号、哪些调用方受到了
牵连」无工具可看——只能靠记忆或整读。本工具临时解析两份源码的顶层结构，
输出符号级与调用方级 diff（不依赖卡片文件，直接对比源码快照更真实）：

  对比目标三选一：
    --rev <旧文件路径>      手头留有改前副本（如备份目录里的原样文件）
    --last-backup <模块名>  自动取 backup_files/latest_backup/**/<同名文件> 最新一份
    --graph                当前 import 图 vs 上次 gen_module_cards 留下的图
                            （调用方变化；需先跑过工具1）

用法：
    python tools/card_diff.py core/xiaoxi_engine/compat_router.py --last-backup compat_router
    python tools/card_diff.py core/config.py --rev backup_files/latest_backup/x/...
"""
from __future__ import annotations

import ast
import io
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROOTS = [PROJECT_ROOT / "backup_files" / "latest_backup",
                PROJECT_ROOT / "backup_files" / "superseded_backups"]
GRAPH_PATH = PROJECT_ROOT / "test_output" / "_module_graph.json"


def _top_symbols(path: Path) -> dict[str, str]:
    """顶层 def/class → {名: 'class L12' / 'def L34'}；解析失败返回 {}。"""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError):
        return {}
    out: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            out[node.name] = f"class L{node.lineno}"
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = f"def L{node.lineno}"
    return out


def _find_backup(module_name: str) -> Path | None:
    """backup_files 下按文件名匹配的最新一份备份。"""
    candidates = [
        (p.stat().st_mtime, p)
        for root in BACKUP_ROOTS if root.is_dir()
        for p in root.rglob(f"{module_name}.py")
    ]
    return max(candidates)[1] if candidates else None


def _print_sym_diff(name: str, old: dict, new: dict) -> list[str]:
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    moved = sorted(k for k in old.keys() & new.keys() if old[k] != new[k])
    print(f"=== 符号 diff：{name} ===")
    print(f"新增 {len(added)} | 删除 {len(removed)} | 行号漂移 {len(moved)}")
    for k in added:
        print(f"  + {k} ({new[k]})")
    for k in removed:
        print(f"  - {k} ({old[k]})")
    for k in moved:
        print(f"  ~ {k}: {old[k]} → {new[k]}")
    return added + removed + moved


def _graph_callers_diff(module: str) -> None:
    if not GRAPH_PATH.is_file():
        print("ℹ 无 import 图缓存（先跑 tools/gen_module_cards.py）")
        return
    graph = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    current: dict[str, list[str]] = {}
    for m in graph["modules"]:
        for dep in m["deps"]:
            current.setdefault(dep, [])
            if m["module"] not in current[dep]:
                current[dep].append(m["module"])
    fresh = _build_callers([module])
    old = set(graph["callers"].get(module, []))
    new = set(fresh.get(module, []))
    if old == new:
        print(f"调用方无变化（{len(new)} 个）")
        return
    print(f"=== 调用方 diff：{module}（图缓存 → 当前源码）===")
    for c in sorted(new - old):
        print(f"  + {c}")
    for c in sorted(old - new):
        print(f"  - {c}")


def _build_callers(seeds: list[str]) -> dict[str, list[str]]:
    """轻量重建：只扫 core/ 中 import 这些种子的文件（比全图快）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "gen_module_cards", PROJECT_ROOT / "tools" / "gen_module_cards.py")
    if spec is None or spec.loader is None:
        msg = "无法加载 gen_module_cards.py"
        raise ImportError(msg)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    callers: dict[str, list[str]] = {s: [] for s in seeds}
    seed_names = set(seeds)
    for m in mod.build_graph()["modules"]:
        for dep in m["deps"]:
            if dep in seed_names and m["module"] not in callers[dep]:
                callers[dep].append(m["module"])
    return callers


def _resolve_old_path(argv: list[str], module_name: str) -> Path | None:
    """按 --rev / --last-backup 解析旧文件路径；未给模式返回 None，失败返回特殊值。"""
    if "--rev" in argv:
        return PROJECT_ROOT / argv[argv.index("--rev") + 1]
    if "--last-backup" in argv:
        return _find_backup(argv[argv.index("--last-backup") + 1])
    return None


def _configure_output() -> None:
    import contextlib
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")


def main(argv: list[str]) -> int:
    _configure_output()
    usage = "用法: card_diff.py <模块路径> --rev <旧文件> | --last-backup <模块名> | --graph"
    if "--help" in argv or "-h" in argv:
        print(usage)
        return 0
    args = [a for a in argv if not a.startswith("-")]
    if not args:
        print(usage)
        return 2
    target = PROJECT_ROOT / args[0]
    if not target.is_file():
        print(f"FAIL 目标不存在: {args[0]}")
        return 1
    module_name = target.stem

    if "--graph" in argv:
        _graph_callers_diff(module_name)
        print("CARD-DIFF-OK")
        return 0

    old_path = _resolve_old_path(argv, module_name)
    if old_path is None:
        print("需要 --rev / --last-backup / --graph 之一")
        return 2
    if not old_path.is_file():
        print(f"FAIL 旧文件不存在: {old_path}")
        return 1

    print(f"旧: {old_path.relative_to(PROJECT_ROOT)}")
    print(f"新: {target.relative_to(PROJECT_ROOT)}")
    _print_sym_diff(module_name, _top_symbols(old_path), _top_symbols(target))
    print("CARD-DIFF-OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
