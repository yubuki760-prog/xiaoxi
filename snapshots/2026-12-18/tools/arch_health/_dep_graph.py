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


def _iter_py_files(root: Path | None = None):
    scan_root = root or ROOT
    for target in TARGETS:
        p = scan_root / target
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


def _module_name(path: Path, root: Path | None = None) -> str:
    """文件路径 → 模块名（相对项目根的点分路径）。"""
    try:
        rel = path.relative_to(root or ROOT)
    except ValueError:
        return path.stem
    parts = list(rel.parts)
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]  # 去掉 .py
    return ".".join(parts)


def _relative_base(module_name: str, level: int, module: str | None,
                   is_package: bool) -> str:
    """把 ImportFrom 的 level/module 解析为完整绝对模块前缀。

    level=1 表示当前包。普通模块的包名是去掉文件末段；包 __init__ 的
    包名就是模块自身。level>1 时每多一级再向上退一层。
    """
    parts = module_name.split(".")
    package_parts = parts if is_package else parts[:-1]
    if level > 1:
        package_parts = package_parts[:-(level - 1)]
    if level == 0:
        package_parts = []
    if module:
        package_parts.extend(module.split("."))
    return ".".join(package_parts)


def _parse_imports(tree: ast.AST, module_name: str,
                   is_package: bool = False) -> list[tuple[str, str, int]]:
    """提取候选导入边。

    返回 [(目标模块, 类型, 候选组), ...]。``from core import paths`` 中的
    paths 可能是子模块，也可能是 core/__init__ 导出的符号，因此同组同时
    保留 child/base 候选，第二轮按真实存在的模块精确裁决。
    """
    imports: list[tuple[str, str, int]] = []
    group = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                group += 1
                imports.append((alias.name, "import", group))
        elif isinstance(node, ast.ImportFrom):
            base = _relative_base(module_name, node.level, node.module, is_package)
            if not base:
                continue
            for alias in node.names:
                group += 1
                imports.append((base, "base_fallback", group))
                if alias.name != "*":
                    imports.append((f"{base}.{alias.name}", "child", group))
    return imports


def _literal_import_name(node: ast.Call) -> str | None:
    """从 import_module('x') / __import__('x') 提取字面量模块名。"""
    if not node.args:
        return None
    first = node.args[0]
    if not isinstance(first, ast.Constant) or not isinstance(first.value, str):
        return None
    if isinstance(node.func, ast.Attribute) and node.func.attr == "import_module":
        return first.value
    if isinstance(node.func, ast.Name) and node.func.id == "__import__":
        return first.value
    return None


def _dynamic_candidates(tree: ast.AST) -> dict:
    """收集无法可靠解析为静态边的动态导入/属性访问线索。"""
    import_calls: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _literal_import_name(node)
            if name:
                import_calls.add(name)
    module_getattr = any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__getattr__"
        for node in getattr(tree, "body", [])
    )
    class_getattr = any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__getattr__"
        for node in ast.walk(tree)
    ) and not module_getattr
    return {
        "import_calls": sorted(import_calls),
        "module_getattr": module_getattr,
        "class_getattr": class_getattr,
    }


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


def _scan_file(path: Path, modules: dict, package_modules: dict,
               root: Path | None = None, skipped: list[str] | None = None) -> None:
    """第一轮：解析单个文件的 AST，登记模块信息。"""
    try:
        with open(path, encoding="utf-8-sig") as f:
            source = f.read()
        tree = ast.parse(source, filename=str(path))
    except (SyntaxError, UnicodeDecodeError):
        return
    except OSError:
        if skipped is not None:
            try:
                skipped.append(str(path.relative_to(root or ROOT)))
            except ValueError:
                skipped.append(str(path))
        return

    scan_root = root or ROOT
    name = _module_name(path, scan_root)
    pkg = name.split(".")[0] if "." in name else name
    is_package = path.name == "__init__.py"

    modules[name] = {
        "file": str(path.relative_to(scan_root)),
        "package": pkg,
        "is_package": is_package,
        "symbol_count": _count_internal_symbols(tree),
        "internal_refs": _count_internal_refs(tree, name),
        "raw_imports": _parse_imports(tree, name, is_package),
        "dynamic": _dynamic_candidates(tree),
    }
    package_modules[pkg].append(name)


def _resolve_import_target(target: str, group: int, kind: str,
                           modules: dict, source_name: str = "") -> str | None:
    """把候选导入解析为真实存在的项目模块。

    同一 ImportFrom 的 child/base 候选共享 group：child 是真实模块时优先；
    否则保留 base（表示从包/模块导入符号）。脚本目录常用的无包名导入
    （如 tools/arch_health/arch_drift.py 的 ``from _cli_common import ...``）
    回退到源模块同目录解析。
    """
    if target in modules:
        return target
    if source_name and "." not in target:
        sibling = f"{source_name.rsplit('.', 1)[0]}.{target}"
        if sibling in modules:
            return sibling
    if kind == "base_fallback":
        return None
    # import core.config 即使目标是包内符号，也至少归到顶层包。
    if kind == "import":
        top = target.split(".")[0]
        return top if top in modules else None
    return None


def _resolved_edges(info: dict, modules: dict, self_name: str) -> list[tuple[str, str]]:
    """裁决单个模块的候选导入，并按目标模块去重。"""
    resolved: dict[int, tuple[str, str]] = {}
    for target, kind, group in info["raw_imports"]:
        actual = _resolve_import_target(target, group, kind, modules, self_name)
        if not actual or actual == self_name:
            continue
        # child 优先于同组 base_fallback；同优先级保留首个。
        replace_candidate = group not in resolved or kind == "child"
        if replace_candidate:
            resolved[group] = (actual, kind)
    by_target: dict[str, str] = {}
    for actual, kind in resolved.values():
        if actual not in by_target or kind == "child":
            by_target[actual] = kind
    return sorted(by_target.items())


def _filter_internal_imports(modules: dict, package_modules: dict, reverse: dict) -> None:
    """第二轮：保留完整模块级项目依赖并构建反向图。

    同包依赖不再被过滤；这是影响面分析的事实基础。包级跨包指标由
    ``_collect_fan_out/_collect_fan_in`` 另行聚合，因此两种口径不混用。
    """
    del package_modules  # 保留参数以兼容既有调用约定
    for name, info in modules.items():
        unique = _resolved_edges(info, modules, name)
        info["imports"] = unique
        info["fan_out_count"] = len(unique)
        for target, _kind in unique:
            if name not in reverse[target]:
                reverse[target].append(name)
    for name, info in modules.items():
        info["fan_in_count"] = len(reverse.get(name, ()))


def _collect_fan_out(pkg: str, mod_list: list, modules: dict) -> tuple[set, int, int]:
    """统计包的扇出依赖与符号/内部引用总量。"""
    fan_out = set()  # 这个包依赖了哪些其他包
    total_symbols = 0
    total_internal_refs = 0
    for m in mod_list:
        info = modules[m]
        fan_out.update(
            t.split(".")[0] for t, _ in info["imports"]
            if t.split(".")[0] != pkg
        )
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
    """计算单个包的跨包扇入/扇出、包内依赖边和内聚度指标。"""
    fan_out, total_symbols, total_internal_refs = _collect_fan_out(pkg, mod_list, modules)
    fan_in = _collect_fan_in(pkg, modules, reverse)
    module_set = set(mod_list)
    internal_import_edges = sum(
        1 for module in mod_list
        for target, _kind in modules[module]["imports"]
        if target in module_set
    )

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
        "internal_import_edges": internal_import_edges,
        "instability": round(instability, 3),
        "cohesion_approx": round(cohesion, 4),
    }


def build_graph(root: Path | None = None, targets: list[str] | tuple[str, ...] | None = None) -> dict:
    """构建完整依赖图；root/targets 可注入隔离测试，生产默认口径不变。"""
    scan_root = root or ROOT
    scan_targets = targets or TARGETS
    modules = {}
    reverse = defaultdict(list)
    package_modules = defaultdict(list)  # 包 → 子模块列表
    skipped_files: list[str] = []
    missing_targets: list[str] = []

    for target in scan_targets:
        path_root = scan_root / target
        if target == "*.py":
            candidates = sorted(scan_root.glob("*.py"))
        else:
            candidates = [path_root] if path_root.is_file() else _walk_py_files(path_root) if path_root.is_dir() else []
            if not candidates:
                missing_targets.append(target)
        for path in candidates:
            _scan_file(path, modules, package_modules, scan_root, skipped=skipped_files)

    _filter_internal_imports(modules, package_modules, reverse)

    # 计算包级指标
    packages = {pkg: _calc_package_metrics(pkg, mod_list, modules, reverse)
                for pkg, mod_list in package_modules.items()}

    return {
        "graph_version": 2,
        "resolution": "full-module-static-v2",
        "modules": modules,
        "packages": packages,
        "reverse": dict(reverse),
        "module_count": len(modules),
        "package_count": len(packages),
        "skipped_files": skipped_files,
        "missing_targets": missing_targets,
    }
