"""
_dep_graph.py — 共享模块依赖图构建（5 个架构健康工具共用）

构建项目级模块依赖图，输出：
  - modules: { 模块名: {file, package, symbols, ...} }
  - imports: { 模块名: [ (目标模块名, 导入类型) ] }
  - reverse: { 模块名: [ 被哪些模块 import ] }

纯 Python AST，零外部依赖。
"""

import ast
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TARGETS = ["core", "plugins", "launcher", "tools", "packaging", "macros", "migrations", "main.py"]
EXCLUDE_DIRS = {".runtime", "backup_files", "test_output", "code_fix_report",
                "__pycache__", ".venv", "node_modules", ".git", ".trae"}


def _iter_py_files():
    for target in TARGETS:
        p = ROOT / target
        if p.is_file() and p.suffix == ".py":
            yield p
        elif p.is_dir():
            yield from _walk_py_files(p)


def _walk_py_files(p):
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                yield Path(root) / f


def _module_name(path: Path) -> str:
    """文件路径 → 模块名（相对项目根的点分路径）。"""
    try:
        rel = path.relative_to(ROOT)
    except ValueError:
        return path.stem
    parts = list(rel.parts)
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]  # 去掉 .py
    return ".".join(parts)


def _parse_imports(tree: ast.AST, module_name: str) -> list[tuple[str, str]]:
    """从 AST 提取 import 关系。返回 [(目标模块, 类型), ...]。"""
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((alias.name.split(".")[0], "import") for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                base = node.module.split(".")[0]
                imports.append((base, "from"))
            elif node.level > 0:
                # 相对导入，解析成绝对模块名
                parts = module_name.split(".")
                if node.level >= len(parts):
                    continue
                parent = ".".join(parts[:-node.level])
                if node.module:
                    parent = f"{parent}.{node.module.split('.')[0]}"
                imports.append((parent.split(".")[0], "relative"))
    return imports


def _count_internal_symbols(tree: ast.AST) -> int:
    """统计模块顶层的函数+类数量（用于内聚度计算的分母）。"""
    count = 0
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            # 只算顶层的，方法不算（与 internal_refs 只认顶层符号的口径一致）
            count += 1
    return max(count, 1)  # 避免除零


def _count_internal_refs(tree: ast.AST, module_name: str) -> int:
    """统计模块内部符号之间的相互引用次数（内聚度分子）。"""
    # 先收集模块内定义的符号名
    local_names = set()
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local_names.add(node.name)
    if len(local_names) < 2:
        return 0
    # 再数模块内使用了多少个本地符号
    refs = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in local_names:
            refs += 1
    return refs


def _scan_file(path: Path, modules: dict, package_modules: dict) -> None:
    """第一轮：解析单个文件的 AST，登记模块信息。"""
    try:
        with open(path, encoding="utf-8-sig") as f:
            source = f.read()
        tree = ast.parse(source, filename=str(path))
    except (SyntaxError, UnicodeDecodeError):
        return

    name = _module_name(path)
    pkg = name.split(".")[0] if "." in name else name

    modules[name] = {
        "file": str(path.relative_to(ROOT)),
        "package": pkg,
        "symbol_count": _count_internal_symbols(tree),
        "internal_refs": _count_internal_refs(tree, name),
        "raw_imports": _parse_imports(tree, name),
    }
    package_modules[pkg].append(name)


def _filter_internal_imports(modules: dict, package_modules: dict, reverse: dict) -> None:
    """第二轮：过滤出项目内 import，构建反向图。"""
    project_pkgs = set(package_modules.keys())
    for name, info in modules.items():
        internal = [(t, typ) for t, typ in info["raw_imports"] if t in project_pkgs and t != info["package"]]
        # 去重
        seen = set()
        unique = []
        for t, typ in internal:
            if t not in seen:
                seen.add(t)
                unique.append((t, typ))
        info["imports"] = unique  # 项目内依赖的包
        for t, _ in unique:
            reverse[t].append(name)


def _collect_fan_out(pkg: str, mod_list: list, modules: dict) -> tuple[set, int, int]:
    """统计包的扇出依赖与符号/内部引用总量。"""
    fan_out = set()  # 这个包依赖了哪些其他包
    total_symbols = 0
    total_internal_refs = 0
    for m in mod_list:
        info = modules[m]
        fan_out.update(t for t, _ in info["imports"] if t != pkg)
        total_symbols += info["symbol_count"]
        total_internal_refs += info["internal_refs"]
    return fan_out, total_symbols, total_internal_refs


def _collect_fan_in(pkg: str, modules: dict, reverse: dict) -> set:
    """统计哪些外部包依赖这个包（扇入）。"""
    fan_in = set()
    for dep_mod, dep_list in reverse.items():
        # dep_mod 是模块名，看它的包是不是 pkg
        dep_info = modules.get(dep_mod)
        if dep_info is None or dep_info["package"] != pkg:
            continue
        # 哪些外部包的模块引用了这个包的模块
        for src in dep_list:
            src_info = modules.get(src)
            if src_info is not None and src_info["package"] != pkg:
                fan_in.add(src_info["package"])
    return fan_in


def _calc_package_metrics(pkg: str, mod_list: list, modules: dict, reverse: dict) -> dict:
    """计算单个包的扇入/扇出/不稳度/内聚度指标。"""
    fan_out, total_symbols, total_internal_refs = _collect_fan_out(pkg, mod_list, modules)
    fan_in = _collect_fan_in(pkg, modules, reverse)

    # 不稳定度 I = fan_out / (fan_in + fan_out)
    total_dep = len(fan_in) + len(fan_out)
    instability = len(fan_out) / total_dep if total_dep > 0 else 0.0
    # 内聚度近似：内部引用数 / (符号数²)
    cohesion = total_internal_refs / (total_symbols * total_symbols) if total_symbols > 0 else 0.0

    return {
        "modules": len(mod_list),
        "symbols": total_symbols,
        "fan_in": sorted(fan_in),
        "fan_out": sorted(fan_out),
        "fan_in_count": len(fan_in),
        "fan_out_count": len(fan_out),
        "instability": round(instability, 3),
        "cohesion_approx": round(cohesion, 4),
    }


def build_graph() -> dict:
    """构建完整依赖图。"""
    modules = {}
    reverse = defaultdict(list)
    package_modules = defaultdict(list)  # 包 → 子模块列表

    for path in _iter_py_files():
        _scan_file(path, modules, package_modules)

    _filter_internal_imports(modules, package_modules, reverse)

    # 计算包级指标
    packages = {pkg: _calc_package_metrics(pkg, mod_list, modules, reverse)
                for pkg, mod_list in package_modules.items()}

    return {
        "modules": modules,
        "packages": packages,
        "module_count": len(modules),
        "package_count": len(packages),
    }
