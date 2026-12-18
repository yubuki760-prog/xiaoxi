#!/usr/bin/env python3
"""改动→最小测试集选择器（compat_toolset_20261012 · 工具4）。

目的：迭代期不必每轮整跑 2min 回归总闸——按 import 图（工具1 的
test_output/_module_graph.json，单一事实源，禁另建第二份图）算改动文件的
反向依赖闭包，映射到最小 pytest 集合；交付前仍必须整跑总闸（本工具不替代底线）。

用法：
    python tools/tests_for_changes.py core/config.py core/xiaoxi_engine/pipeline/facade.py
    python tools/tests_for_changes.py --depth 1 core/gui.py
"""
from __future__ import annotations

import importlib.util
import io
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GRAPH_PATH = PROJECT_ROOT / "test_output" / "_module_graph.json"
GEN_SCRIPT = PROJECT_ROOT / "tools" / "gen_module_cards.py"
MAX_AFFECTED = 40


def _load_gen_module():
    spec = importlib.util.spec_from_file_location("gen_module_cards", GEN_SCRIPT)
    if spec is None or spec.loader is None:
        msg = "无法加载 gen_module_cards.py"
        raise ImportError(msg)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ensure_graph() -> dict:
    if not GRAPH_PATH.is_file():
        GRAPH_PATH.parent.mkdir(parents=True, exist_ok=True)
        GRAPH_PATH.write_text(json.dumps(_load_gen_module().build_graph(), ensure_ascii=False),
                              encoding="utf-8")
    return json.loads(GRAPH_PATH.read_text(encoding="utf-8"))


def _module_of(rel: str, modules: list[dict]) -> str | None:
    for m in modules:
        if m["path"] == rel:
            return m["module"]
    stem = Path(rel).stem
    for m in modules:
        if m["module"].split(".")[-1] == stem:
            return m["module"]
    return None


def _affected_closure(seeds: list[str], callers: dict, module_names: set[str],
                      depth: int) -> list[str]:
    affected: list[str] = [s for s in seeds if s not in module_names]
    frontier = [s for s in seeds if s in module_names]
    seen = set(frontier)
    for _ in range(depth + 1):
        nxt = []
        for mod in frontier:
            for c in callers.get(mod, []):
                if c not in seen:
                    seen.add(c)
                    nxt.append(c)
        affected.extend(frontier)
        frontier = nxt
    affected.extend(frontier)
    return list(dict.fromkeys(affected))[:MAX_AFFECTED]


def _seed_stem(seed: str) -> str:
    """路径/模块种子取文件主名（防 "py" 扩展名全选）。"""
    if "/" in seed or "\\" in seed or seed.endswith(".py"):
        return Path(seed).stem
    return seed.split(".")[-1]


def _select_tests(affected: list[str], test_refs: dict, module_names: set[str]) -> list[str]:
    hit_modules = {a for a in affected if a in module_names}
    tests = [tf for tf, mods in test_refs.items() if set(mods) & hit_modules]
    for a in affected:
        stem = _seed_stem(a)
        if len(stem) < 3:
            continue
        tests += [tf for tf in test_refs if stem in Path(tf).name]
    return sorted(set(tests))


def _parse_args(argv: list[str]) -> tuple[int, list[str]]:
    depth, paths = 2, []
    i = 0
    while i < len(argv):
        if argv[i] == "--depth":
            if i + 1 >= len(argv):
                msg = "--depth 缺少整数参数"
                raise ValueError(msg)
            try:
                depth = int(argv[i + 1])
            except ValueError as exc:
                msg = f"--depth 必须是整数，收到 {argv[i + 1]!r}"
                raise ValueError(msg) from exc
            if depth < 0:
                msg = "--depth 必须大于等于 0"
                raise ValueError(msg)
            i += 2
            continue
        paths.append(argv[i])
        i += 1
    return depth, paths


def _path_seeds(paths: list[str], modules: list[dict]) -> list[str]:
    """把命令行路径转成模块种子；绝对路径仅在工程内时转相对路径。"""
    seeds = []
    for path in paths:
        abs_path = Path(path)
        rel = (str(abs_path.resolve().relative_to(PROJECT_ROOT))
               if abs_path.is_absolute() else path)
        seeds.append(_module_of(rel.replace("\\", "/"), modules) or rel)
    return seeds


def _force_utf8_output() -> None:
    """尽力把 stdout/stderr 切到容错编码（Windows 控制台容错）。"""
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_s, io.TextIOWrapper):
                _s.reconfigure(errors="replace")


def main(argv: list[str]) -> int:
    _force_utf8_output()
    usage = "用法: tests_for_changes.py [--depth N] <改动文件...>"
    if "--help" in argv or "-h" in argv:
        print(usage)
        print("--depth N: 反向依赖闭包层数，默认 2，且 N >= 0")
        return 0
    try:
        depth, paths = _parse_args(argv)
    except ValueError as exc:
        print(f"参数错误: {exc}")
        print(usage)
        return 2
    if not paths:
        print(usage)
        return 2

    graph = _ensure_graph()
    modules = graph["modules"]
    module_names = {m["module"] for m in modules}
    seeds = _path_seeds(paths, modules)

    affected = _affected_closure(seeds, graph["callers"], module_names, depth)
    tests = _select_tests(affected, graph["test_refs"], module_names)

    print("受影响模块闭包:")
    for a in affected:
        print("  -", a)
    print("最小测试集:")
    for t in tests:
        print("  -", t)
    if tests:
        print("CMD: .runtime\\python311_full\\python.exe -m pytest " + " ".join(tests) + " -q")
    else:
        print("CMD: （无直接映射测试；交付前整跑 python tools/run_regression_gate.py）")
    print("提醒: 本工具只省迭代轮次，交付底线仍是整跑回归总闸")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
