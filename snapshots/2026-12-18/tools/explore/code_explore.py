r"""
code_explore.py — 项目代码探索工具（纯 Python AST，零额外依赖）

用法：
  .runtime\python311_full\python.exe tools\explore\code_explore.py <子命令> [选项]

子命令：
  structure <文件>        输出文件的代码结构（类/函数/方法列表）
  find-def <符号名>       在项目中查找函数/类定义（支持模糊匹配）
  find-refs <符号名>      在项目中查找符号的引用（AST 级，比 rg 精准）
  build-index             构建项目级符号索引（存 code_fix_report/code_index.json）
  query-index <关键词>    查询已构建的符号索引
"""

import ast
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path

# ── 配置 ──────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent.parent
TARGETS = ["core", "plugins", "launcher", "tools", "packaging", "macros", "migrations", "main.py"]
INDEX_PATH = ROOT / "code_fix_report" / "code_index.json"
EXCLUDE_DIRS = {".runtime", "backup_files", "test_output", "code_fix_report",
                "__pycache__", ".venv", "node_modules", ".git"}


# ── 核心：遍历 Python 文件 ────────────────────────────────────────────

def _walk_dir(p: Path) -> Iterator[Path]:
    """递归遍历目录下所有 .py 文件（排除 EXCLUDE_DIRS 与隐藏目录）。"""
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                yield Path(root) / f


def iter_py_files(targets: list[str] | None = None) -> Iterator[Path]:
    """遍历目标目录下所有 .py 文件。"""
    if targets is None:
        targets = TARGETS
    for target in targets:
        p = ROOT / target
        if p.is_file() and p.suffix == ".py":
            yield p
        elif p.is_dir():
            yield from _walk_dir(p)


def parse_file(path: Path) -> ast.AST | None:
    """安全解析 Python 文件，失败返回 None。"""
    try:
        with open(path, encoding="utf-8") as f:
            source = f.read()
        # 去掉 BOM
        if source.startswith("\ufeff"):
            source = source[1:]
        return ast.parse(source, filename=str(path))
    except (SyntaxError, UnicodeDecodeError, OSError):
        return None


# ── 结构提取 ─────────────────────────────────────────────────────────

def extract_structure(tree: ast.AST) -> list[dict]:
    """从 AST 提取类/函数结构。"""
    result = []

    def _extract(node: ast.AST, parent: str = ""):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                info = {
                    "kind": "class",
                    "name": child.name,
                    "lineno": child.lineno,
                    "end_lineno": child.end_lineno or child.lineno,
                    "parent": parent,
                    "bases": [b.id if isinstance(b, ast.Name) else ast.unparse(b) if hasattr(ast, "unparse") else "..." for b in child.bases],
                }
                result.append(info)
                _extract(child, parent=child.name)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = [a.arg for a in child.args.args]
                info = {
                    "kind": "method" if parent else "function",
                    "name": child.name,
                    "lineno": child.lineno,
                    "end_lineno": child.end_lineno or child.lineno,
                    "parent": parent,
                    "args": args,
                }
                result.append(info)
                _extract(child, parent=child.name)

    _extract(tree)
    return result


# ── 引用查找 ─────────────────────────────────────────────────────────

def find_references(tree: ast.AST, symbol: str) -> list[int]:
    """在 AST 中查找符号的引用行号（AST 级，比文本搜索精准）。"""
    # 函数/类名引用
    lines = [
        node.lineno
        for node in ast.walk(tree)
        if (isinstance(node, ast.Name) and node.id == symbol)
        or (isinstance(node, ast.Attribute) and node.attr == symbol)
        or (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == symbol)
    ]
    return sorted(set(lines))


# ── 索引构建 ─────────────────────────────────────────────────────────

def build_index() -> dict:
    """构建全项目符号索引。"""
    index: dict[str, list[dict]] = {"functions": [], "classes": [], "methods": []}
    file_count = 0

    for path in iter_py_files():
        tree = parse_file(path)
        if tree is None:
            continue
        file_count += 1
        rel_path = str(path.relative_to(ROOT))
        structs = extract_structure(tree)
        for s in structs:
            entry = {
                "file": rel_path,
                "name": s["name"],
                "lineno": s["lineno"],
                "end_lineno": s["end_lineno"],
            }
            if s["kind"] == "class":
                entry["bases"] = s["bases"]
                index["classes"].append(entry)
            elif s["kind"] == "function":
                entry["args"] = s["args"]
                index["functions"].append(entry)
            elif s["kind"] == "method":
                entry["parent"] = s["parent"]
                entry["args"] = s["args"]
                index["methods"].append(entry)

    meta = {"file_count": file_count,
            "functions": len(index["functions"]),
            "classes": len(index["classes"]),
            "methods": len(index["methods"])}
    return {"meta": meta, **index}


# ── CLI 入口 ─────────────────────────────────────────────────────────

def _format_symbol(s: dict) -> str:
    """将单个符号格式化为一行输出。"""
    indent = "  " if s["parent"] else ""
    if s["kind"] == "class":
        bases = f"({', '.join(s['bases'])})" if s["bases"] else ""
        return f"{s['lineno']:>4}  {indent}class {s['name']}{bases}"
    args_str = ", ".join(s["args"][:8])
    if len(s["args"]) > 8:
        args_str += ", ..."
    prefix = s["parent"] + "." if s["parent"] else ""
    return f"{s['lineno']:>4}  {indent}{prefix}{s['name']}({args_str})"


def cmd_structure(args: list[str]):
    """输出文件结构。"""
    if not args:
        print("用法: structure <文件路径>")
        sys.exit(1)
    path = Path(args[0])
    if not path.is_absolute():
        path = ROOT / path
    tree = parse_file(path)
    if tree is None:
        print(f"无法解析: {path}")
        sys.exit(1)
    structs = extract_structure(tree)
    rel = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
    print(f"# {rel}  ({len(structs)} 个符号)")
    for s in structs:
        print(_format_symbol(s))


def cmd_find_def(args: list[str]):
    """查找符号定义。"""
    if not args:
        print("用法: find-def <符号名> [--exact]")
        sys.exit(1)
    exact = "--exact" in args
    symbol = args[0]
    found = []
    for path in iter_py_files():
        tree = parse_file(path)
        if tree is None:
            continue
        structs = extract_structure(tree)
        rel = str(path.relative_to(ROOT))
        for s in structs:
            match = (s["name"] == symbol) if exact else (symbol.lower() in s["name"].lower())
            if match:
                found.append((rel, s))
    if not found:
        print(f"未找到: {symbol}")
        return
    print(f"找到 {len(found)} 个匹配:")
    print("-" * 60)
    for rel, s in found:
        kind = s["kind"]
        parent = f"{s['parent']}." if s.get("parent") else ""
        print(f"{rel}:{s['lineno']}  [{kind}]  {parent}{s['name']}")


def cmd_find_refs(args: list[str]):
    """查找符号引用（AST 级）。"""
    if not args:
        print("用法: find-refs <符号名>")
        sys.exit(1)
    symbol = args[0]
    found = []
    for path in iter_py_files():
        tree = parse_file(path)
        if tree is None:
            continue
        lines = find_references(tree, symbol)
        if lines:
            rel = str(path.relative_to(ROOT))
            found.append((rel, lines))
    if not found:
        print(f"未找到引用: {symbol}")
        return
    total = sum(len(lines) for _, lines in found)
    print(f"在 {len(found)} 个文件中找到 {total} 处引用:")
    print("-" * 60)
    for rel, lines in found:
        print(f"{rel}:  {len(lines)} 处 → 行 {', '.join(map(str, lines[:10]))}"
              f"{' ...' if len(lines) > 10 else ''}")


def cmd_build_index(args: list[str]):
    """构建符号索引。"""
    print("正在构建符号索引...")
    index = build_index()
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    m = index["meta"]
    print(f"完成！索引文件: {INDEX_PATH}")
    print(f"  文件数: {m['file_count']}")
    print(f"  函数: {m['functions']}")
    print(f"  类: {m['classes']}")
    print(f"  方法: {m['methods']}")


def _print_matches(clabel: str, items: list[dict], keyword: str) -> int:
    """输出单类别匹配结果，返回匹配数量。"""
    matches = [
        it for it in items
        if isinstance(it, dict) and keyword in str(it.get("name", "")).lower()
    ]
    if not matches:
        return 0
    print(f"\n=== {clabel} ({len(matches)}) ===")
    for it in matches[:20]:  # 每类最多显示 20 条
        extra = ""
        if it.get("args"):
            extra = f"({', '.join(it['args'][:5])}{', ...' if len(it['args']) > 5 else ''})"
        parent = f"{it.get('parent', '')}." if it.get("parent") else ""
        print(f"  {it['file']}:{it['lineno']}  {parent}{it['name']}{extra}")
    if len(matches) > 20:
        print(f"  ... 还有 {len(matches) - 20} 条，缩小关键词继续查")
    return len(matches)


def _load_valid_query_index() -> dict:
    """读取并校验符号索引；无效时沿用原命令的退出码与提示。"""
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"索引无法读取，请重新运行 build-index: {exc}")
        sys.exit(1)
    if not isinstance(index, dict):
        print("索引结构无效，请重新运行 build-index")
        sys.exit(1)
    if any(not isinstance(index.get(key, []), list) for key in ("functions", "classes", "methods")):
        print("索引列表结构无效，请重新运行 build-index")
        sys.exit(1)
    return index


def cmd_query_index(args: list[str]):
    """查询符号索引。"""
    if not args:
        print("用法: query-index <关键词> [--type func|class|method]")
        sys.exit(1)
    if not INDEX_PATH.exists():
        print("索引不存在，请先运行: build-index")
        sys.exit(1)
    keyword = args[0].lower()
    type_filter = None
    if "--type" in args:
        idx = args.index("--type")
        if idx + 1 < len(args):
            type_filter = args[idx + 1]

    index = _load_valid_query_index()

    categories = {
        "func": ("函数", index.get("functions", [])),
        "class": ("类", index.get("classes", [])),
        "method": ("方法", index.get("methods", [])),
    }
    if type_filter and type_filter in categories:
        categories = {type_filter: categories[type_filter]}

    total = 0
    for (clabel, items) in categories.values():
        total += _print_matches(clabel, items, keyword)

    if total == 0:
        print(f"未找到匹配: {keyword}")
    else:
        print(f"\n共 {total} 个匹配")


COMMANDS = {
    "structure": cmd_structure,
    "struct": cmd_structure,
    "find-def": cmd_find_def,
    "find-refs": cmd_find_refs,
    "build-index": cmd_build_index,
    "query-index": cmd_query_index,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd not in COMMANDS:
        print(f"未知命令: {cmd}")
        print(f"可用命令: {', '.join(COMMANDS)}")
        sys.exit(1)
    COMMANDS[cmd](sys.argv[2:])


if __name__ == "__main__":
    main()
