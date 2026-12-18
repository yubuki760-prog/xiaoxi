"""
impact_analysis.py — 变更影响分析

给定模块/包名，分析"改了它会影响多少东西"。

用法：
  .runtime/python311_full/python.exe tools/arch_health/impact_analysis.py <模块或包> [选项]

选项：
  --depth N    分析到第几层（默认 3）
  --package    输入是包名
  --json       输出 JSON 到 code_fix_report/impact_report.json

典型用途：改文件前先看影响面，决定测试范围。
"""

import json
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from _dep_graph import build_graph  # noqa: E402, RUF100  # 同目录脚本模块，运行时经 sys.path 注入可解析


def _build_reverse(mods):
    """构建“被导入模块 -> 导入方模块”的精确反向映射。"""
    mod_rev = {}
    for m, info in mods.items():
        for target, _kind in info["imports"]:
            mod_rev.setdefault(target, []).append(m)
    for callers in mod_rev.values():
        callers.sort()
    return mod_rev


def _init_bfs(graph, start, is_package):
    """初始化 BFS 起点。返回 (visited, q, label) 或 dict(error)。"""
    mods = graph["modules"]
    visited = {}
    q = deque()
    if is_package:
        if start not in graph["packages"]:
            return {"error": f"找不到包: {start}"}
        starts = [m for m in mods if mods[m]["package"] == start]
        for m in starts:
            visited[m] = 0
            q.append((m, 0))
        label = f"包 {start} ({len(starts)} 模块)"
    else:
        if start not in mods:
            return {"error": f"找不到模块: {start}"}
        visited[start] = 0
        q.append((start, 0))
        label = f"模块 {start}"
    return visited, q, label


def _run_bfs(mods, mod_rev, visited, q, max_depth):
    """执行 BFS 主循环，更新 visited。"""
    while q:
        m, d = q.popleft()
        if d >= max_depth:
            continue
        for dep in mod_rev.get(m, []):
            if dep not in visited:
                visited[dep] = d + 1
                q.append((dep, d + 1))


def _build_result(visited, label, max_depth, total_modules, graph, start):
    """从 visited 构建结果字典，并附直接依赖与测试选择器提示。"""
    by_depth = {}
    for m, d in visited.items():
        if d == 0:
            continue
        by_depth.setdefault(d, []).append(m)
    for modules in by_depth.values():
        modules.sort()
    total = sum(len(v) for v in by_depth.values())
    pct = round(total / total_modules * 100, 1) if total_modules else 0
    start_info = graph["modules"].get(start, {})
    return {
        "start": label,
        "max_depth": max_depth,
        "graph_version": graph.get("graph_version", 1),
        "total_modules": total_modules,
        "total_affected": total,
        "affected_pct": pct,
        "by_depth": by_depth,
        "direct_dependencies": start_info.get("fan_out_count", 0),
        "direct_callers": start_info.get("fan_in_count", 0),
        "test_selector": "python tools/tests_for_changes.py <改动文件...>",
        "dynamic_candidates": start_info.get("dynamic", {}),
    }


def analyze(graph, start, max_depth, is_package):
    mods = graph["modules"]
    mod_rev = _build_reverse(mods)
    init = _init_bfs(graph, start, is_package)
    if "error" in init:
        return init
    visited, q, label = init
    _run_bfs(mods, mod_rev, visited, q, max_depth)
    if is_package:
        direct_dependencies = len({
            target for module in visited
            for target, _kind in mods[module]["imports"]
            if target.split(".")[0] != start
        })
        direct_callers = len({
            caller for module in visited
            for caller in mod_rev.get(module, [])
            if mods.get(caller, {}).get("package") != start
        })
        start_key = ""
    else:
        direct_dependencies = mods[start].get("fan_out_count", 0)
        direct_callers = mods[start].get("fan_in_count", 0)
        start_key = start
    result = _build_result(visited, label, max_depth, len(mods), graph, start_key)
    if is_package:
        result["direct_dependencies"] = direct_dependencies
        result["direct_callers"] = direct_callers
        result["dynamic_candidates"] = {}
    return result


def _has_dynamic(dynamic: dict) -> bool:
    return bool(dynamic.get("import_calls") or dynamic.get("module_getattr")
                or dynamic.get("class_getattr"))


def _risk_rating(pct: float, direct_deps: int) -> str:
    if pct >= 30 or direct_deps >= 50:
        return "🔴 高风险 — 反向影响或自身扇出很高，建议全量回归并核对行为契约"
    if pct >= 10 or direct_deps >= 20:
        return "🟡 中风险 — 需跑相关模块测试"
    return "🟢 局部风险 — 仍需结合动态调用与测试映射判断"


def _print_depth_groups(by_depth: dict) -> None:
    for depth in sorted(by_depth):
        modules = by_depth[depth]
        print(f"  第 {depth} 跳（{len(modules)} 个模块）:")
        for module in sorted(modules)[:10]:
            print(f"    - {module}")
        if len(modules) > 10:
            print(f"    ... 还有 {len(modules) - 10} 个")
        print()


def print_report(r):
    if "error" in r:
        print(f"错误: {r['error']}")
        return
    print("=== 变更影响分析 ===\n")
    print(f"  起点: {r['start']}")
    print(f"  总模块数: {r['total_modules']}")
    print(f"  分析深度: {r['max_depth']} 层")
    print(f"  影响模块数: {r['total_affected']}  ({r['affected_pct']}%)")
    print(f"  直接依赖/直接调用方: {r.get('direct_dependencies', 0)} / "
          f"{r.get('direct_callers', 0)}")
    dynamic = r.get("dynamic_candidates") or {}
    if _has_dynamic(dynamic):
        print("  ⚠️ 含动态导入/__getattr__候选，静态影响面可能不完整，需人工复核")
    print(f"  测试选择器: {r.get('test_selector', 'tools/tests_for_changes.py')}\n")
    _print_depth_groups(r["by_depth"])
    print(f"  影响评级: {_risk_rating(r['affected_pct'], r.get('direct_dependencies', 0))}")


def _wants_help(args):
    """判断命令行是否请求帮助。"""
    return "-h" in args or "--help" in args or "help" in args


def _parse_args(args):
    """解析命令行参数。返回 (target, depth, is_pkg, out_json)。"""
    target = args[0]
    depth = 3
    is_pkg = False
    out_json = False
    i = 1
    while i < len(args):
        if args[i] == "--depth" and i + 1 < len(args):
            depth = int(args[i+1])
            i += 2
        elif args[i] == "--package":
            is_pkg = True
            i += 1
        elif args[i] == "--json":
            out_json = True
            i += 1
        else:
            i += 1
    return target, depth, is_pkg, out_json


def main():
    args = sys.argv[1:]
    if _wants_help(args):
        print(__doc__)
        sys.exit(0)
    if not args or args[0].startswith("-"):
        print(__doc__)
        sys.exit(1)
    target, depth, is_pkg, out_json = _parse_args(args)
    print("正在构建依赖图...")
    g = build_graph()
    print(f"  {g['module_count']} 模块，{g['package_count']} 包\n")
    r = analyze(g, target, depth, is_pkg)
    print_report(r)
    if out_json and "error" not in r:
        out = ROOT / "code_fix_report" / "impact_report.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
        print(f"\nJSON 报告已保存: {out}")


if __name__ == "__main__":
    main()
