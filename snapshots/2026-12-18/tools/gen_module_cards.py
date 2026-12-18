#!/usr/bin/env python3
"""模块一页卡生成器（compat_toolset_20261012 · 工具1）。

目的：30w 行工程下压缩 AI「读码理解」成本——每个 core 模块生成 ~40 行卡片
（职责/入口符号/调用方/被调/配置键/对应测试），AI 接手任何模块先读卡再 ±20 行读码。

强约束（写入 AGENTS.md 索引规则）：
- 纯 AST + 正则，确定性、零 LLM、零网络；全量生成目标 < 60s；
- 卡片是索引不是文档：只给定位信息（符号+行号），不复制实现；
- 同时产出共享 import 图 test_output/_module_graph.json（工具4 复用，单一事实源）。

用法：
    python tools/gen_module_cards.py                # 全量生成卡片+图
    python tools/gen_module_cards.py --graph-only   # 只刷新 import 图
    python tools/gen_module_cards.py --only config  # 只生成指定模块卡片
"""
from __future__ import annotations

import ast
import io
import os
import re
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CORE_DIR = PROJECT_ROOT / "core"
CARDS_DIR = PROJECT_ROOT / "docs" / "module_cards"
GRAPH_PATH = PROJECT_ROOT / "test_output" / "_module_graph.json"
TEST_DIRS = [PROJECT_ROOT / "tests", PROJECT_ROOT / "test_50w", CORE_DIR / "tests"]

CONFIG_KEY_RE = re.compile(r"\b(?:C|config)\.([A-Z][A-Z0-9_]{3,})\b")
CONFIG_GETATTR_RE = re.compile(r"getattr\(\s*(?:C|config)\s*,\s*[\"']([A-Z][A-Z0-9_]{3,})[\"']")

MAX_SYMBOLS = 15
MAX_CALLERS = 10
MAX_KEYS = 10
MAX_TESTS = 5


def _iter_core_modules() -> list[Path]:
    return sorted(p for p in CORE_DIR.rglob("*.py") if p.name != "__pycache__")


def _module_name(path: Path) -> str:
    rel = path.relative_to(CORE_DIR)
    parts = rel.with_suffix("").parts
    return ".".join(parts) if parts[-1] != "__init__" else ".".join(parts[:-1] or ["__init__"])


def _core_leaf(dotted: str) -> str:
    parts = dotted.split(".")
    if parts and parts[0] == "core":
        parts = parts[1:]
    return ".".join(parts) if parts and parts[-1] != "__init__" else ".".join(parts[:-1])


def _sibling_name(path: Path, mod: str) -> str:
    rel = path.relative_to(CORE_DIR)
    pkg = list(rel.with_suffix("").parts[:-1])
    if mod:
        pkg += mod.split(".")
    return ".".join(pkg)


def _dep_of_node(node: ast.AST, path: Path) -> str:
    """单个 import 节点 → core 内依赖模块名；非 core 依赖返回空串。"""
    if isinstance(node, ast.ImportFrom):
        mod = node.module or ""
        if node.level:
            return _sibling_name(path, mod)
        return _core_leaf(mod) if mod.startswith("core") else ""
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name.startswith("core"):
                return _core_leaf(alias.name)
    return ""


def _collect_deps(tree: ast.Module, path: Path) -> list[str]:
    deps = {_dep_of_node(n, path) for n in ast.walk(tree)}
    deps.discard(_module_name(path))
    return sorted(d for d in deps if d)


def _collect_config_keys(src: str) -> list[str]:
    keys = set(CONFIG_KEY_RE.findall(src)) | set(CONFIG_GETATTR_RE.findall(src))
    return sorted(keys)[:MAX_KEYS]


def _purpose_of(tree: ast.Module) -> str:
    doc = ast.get_docstring(tree) or ""
    return next(
        (ln.strip() for ln in doc.splitlines()
         if ln.strip() and not set(ln.strip()) <= set("=-*#_ ")),
        "",
    )[:120]


def _parse_module(path: Path) -> dict:
    """AST 提取单模块事实：职责/符号/core 内依赖/配置键。"""
    src = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {"error": "syntax"}
    classes = [ {"name": n.name, "line": n.lineno}
                for n in tree.body if isinstance(n, ast.ClassDef) ]
    funcs = [ {"name": n.name, "line": n.lineno}
              for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) ]
    return {
        "module": _module_name(path),
        "path": str(path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "lines": len(src.splitlines()),
        "purpose": _purpose_of(tree),
        "classes": classes[:MAX_SYMBOLS],
        "funcs": funcs[:MAX_SYMBOLS],
        "deps": _collect_deps(tree, path),
        "config_keys": _collect_config_keys(src),
        "mtime": path.stat().st_mtime,
    }


def _test_refs(graph_modules: list[str]) -> dict[str, list[str]]:
    """测试文件 → 其引用的 core 模块名列表（模块首段名出现在测试源码）。"""
    refs: dict[str, list[str]] = {}
    names = set(graph_modules)
    for tdir in TEST_DIRS:
        if not tdir.is_dir():
            continue
        for tf in tdir.rglob("test_*.py"):
            src = tf.read_text(encoding="utf-8", errors="replace")
            hit = [m for m in names if re.search(rf"\b{re.escape(m.split('.')[0])}\b", src)]
            if hit:
                refs[str(tf.relative_to(PROJECT_ROOT)).replace("\\", "/")] = sorted(hit)
    return refs


def build_graph() -> dict:
    modules = [_parse_module(p) for p in _iter_core_modules()]
    modules = [m for m in modules if "error" not in m]
    callers: dict[str, list[str]] = {m["module"]: [] for m in modules}
    for m in modules:
        for dep in m["deps"]:
            bucket = callers.setdefault(dep, [])
            if m["module"] not in bucket:
                bucket.append(m["module"])
    return {"generated_at": time.time(), "modules": modules,
            "callers": callers, "test_refs": _test_refs([m["module"] for m in modules])}


def _bullets(items: list[str], empty: str = "- （无）") -> list[str]:
    return list(items) if items else [empty]


def _sym_lines(m: dict) -> list[str]:
    sym = [f"- class `{c['name']}` L{c['line']}" for c in m["classes"]]
    sym += [f"- def `{f['name']}` L{f['line']}" for f in m["funcs"]]
    if len(m["classes"]) + len(m["funcs"]) >= MAX_SYMBOLS:
        sym.append("- …（截断，全量见源码；定位用 code_explore find-def）")
    return _bullets(sym, "- （无顶层符号）")


def render_card(m: dict, callers: list[str], tests: list[str]) -> str:
    caller_lines = _bullets([f"- {c}" for c in callers[:MAX_CALLERS]])
    if len(callers) > MAX_CALLERS:
        caller_lines.append(f"- …共 {len(callers)} 个")
    return "\n".join([
        f"# 模块卡 · core/{m['module']}",
        "",
        f"> 源: `{m['path']}` · {m['lines']} 行 · 卡生成于 mtime {int(m['mtime'])}",
        f"> 职责: {m['purpose'] or '（无 docstring，待补）'}",
        "",
        "## 入口符号（行号定位用，禁止整读源码）",
        *_sym_lines(m),
        "",
        "## 调用方（谁 import 它）",
        *caller_lines,
        "",
        "## 它依赖的 core 模块",
        *_bullets([f"- {d}" for d in m["deps"][:MAX_CALLERS]]),
        "",
        "## 读取的配置键",
        *_bullets([f"- `{k}`" for k in m["config_keys"]]),
        "",
        "## 相关测试",
        *_bullets([f"- {t}" for t in tests[:MAX_TESTS]], "- （无，新增功能须补）"),
        "",
    ])


def main(argv: list[str]) -> int:
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if "--only" in argv and argv.index("--only") + 1 >= len(argv):
        print("用法: python tools/gen_module_cards.py --only <模块名>", file=sys.stderr)
        print("错误: --only 需要模块名", file=sys.stderr)
        return 2
    from baseline_shard_store import atomic_json, write_lock

    with write_lock(PROJECT_ROOT, "module-card-generation", timeout=120):
        return _main_locked(argv, atomic_json)


def _main_locked(argv: list[str], atomic_json) -> int:
    graph_only = "--graph-only" in argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    t0 = time.time()
    graph = build_graph()
    GRAPH_PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(GRAPH_PATH, graph)
    if graph_only:
        print(f"GRAPH-OK {len(graph['modules'])} modules {round(time.time()-t0,1)}s")
        return 0

    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    mod_tests: dict[str, list[str]] = {}
    for tf, mods in graph["test_refs"].items():
        for mod in mods:
            mod_tests.setdefault(mod, []).append(tf)

    index_rows = []
    for m in graph["modules"]:
        if only and only not in m["module"]:
            continue
        card = render_card(m, graph["callers"].get(m["module"], []),
                           mod_tests.get(m["module"], []))
        card_path = CARDS_DIR / f"{m['module'].replace('.', '_')}.md"
        temporary = card_path.with_name(f".{card_path.name}.{os.getpid()}.tmp")
        temporary.write_text(card, encoding="utf-8")
        temporary.replace(card_path)
        index_rows.append(f"| `{m['module']}` | {m['lines']} | {m['purpose'][:40]} |")
    index = [
        "# core 模块卡索引（compat_toolset_20261012 自动生成，禁止手改）",
        "",
        f"> 生成耗时 {round(time.time()-t0,1)}s · 模块数 {len(index_rows)}",
        "> 强约束：理解/修改任一 core 模块前先读对应卡片；卡片 mtime 早于源文件即过期，",
        "> 过期先重跑 `python tools/gen_module_cards.py --only <模块>` 再读。",
        "",
        "| 模块 | 行数 | 职责 |",
        "| --- | --- | --- |",
        *index_rows,
        "",
    ]
    index_path = CARDS_DIR / "_index.md"
    temporary = index_path.with_name(f".{index_path.name}.{os.getpid()}.tmp")
    temporary.write_text("\n".join(index), encoding="utf-8")
    temporary.replace(index_path)
    print(f"CARDS-OK {len(index_rows)} cards {round(time.time()-t0,1)}s -> {CARDS_DIR.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    import contextlib
    for _stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_stream, io.TextIOWrapper):
                _stream.reconfigure(errors="replace")
    raise SystemExit(main(sys.argv[1:]))
