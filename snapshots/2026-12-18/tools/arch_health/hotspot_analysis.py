"""
hotspot_analysis.py — 代码热点分析

用法：
  .runtime/python311_full/python.exe tools/arch_health/hotspot_analysis.py [选项]

选项：
  --top N           显示前 N 个高风险文件（默认 20）
  --sort risk       按风险分排序（默认）
  --sort complexity 按复杂度排序
  --sort size       按代码行数排序
  --sort mi         按可维护性指数排序
  --target DIR      只分析指定目录（可多次）
  --json            输出 JSON 到 code_fix_report/hotspot_report.json

风险分 = (高复杂度块数 × 2 + 极高复杂度块数 × 5) × log2(行数)
  高复杂度块 = 单块圈复杂度 ≥ 10；极高复杂度块 = ≥ 20
  体量大且复杂 → 风险最高（优先治理）
"""

import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

try:
    from radon.complexity import cc_visit
    from radon.metrics import mi_visit
    from radon.raw import analyze as raw_analyze
except ImportError:
    print("错误: radon 未安装")
    sys.exit(1)

EXCLUDE_DIRS = {".runtime", "backup_files", "test_output", "code_fix_report",
                "__pycache__", ".venv", "node_modules", ".git", ".trae", "migrations"}
DEFAULT_TARGETS = ["core", "plugins", "launcher", "tools", "packaging", "macros", "main.py"]
SORT_KEYS = {
    "risk": lambda x: x["risk_score"],
    "complexity": lambda x: x["total_cc"],
    "size": lambda x: x["loc"],
    "mi": lambda x: -(x["mi"] if x["mi"] is not None else -1.0),
}


def iter_py_files(targets):
    files = set()
    for target in targets:
        p = ROOT / target
        if p.is_file() and p.suffix == ".py":
            files.add(p.resolve())
        elif p.is_dir():
            files.update(path.resolve() for path in _collect_dir_py(p))
    return sorted(files)


def _collect_dir_py(p):
    """递归收集目录下的 .py 文件。"""
    found = []
    for root, dirs, fnames in os.walk(p):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
        found.extend(Path(root) / f for f in fnames if f.endswith(".py"))
    return found


def _safe_loc(code):
    try:
        return raw_analyze(code).loc
    except Exception:
        return len(code.splitlines())


def _safe_blocks(code):
    try:
        return cc_visit(code)
    except Exception:
        return []


def _safe_mi(code):
    try:
        return mi_visit(code, multi=False)
    except Exception:
        return None


def analyze_file(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            code = f.read()
    except (UnicodeDecodeError, OSError):
        return None
    rel = str(path.relative_to(ROOT))
    loc = _safe_loc(code)
    blocks = _safe_blocks(code)
    total_cc = sum(b.complexity for b in blocks)
    avg_cc = total_cc / len(blocks) if blocks else 0
    high_cc = sum(1 for b in blocks if b.complexity >= 10)
    extreme_cc = sum(1 for b in blocks if b.complexity >= 20)
    mi = _safe_mi(code)
    size_factor = math.log2(max(loc, 1))
    risk = round((high_cc * 2 + extreme_cc * 5) * size_factor, 1)
    return {"file": rel, "loc": loc, "blocks": len(blocks),
            "total_cc": total_cc, "avg_cc": round(avg_cc, 1),
            "high_cc_blocks": high_cc, "extreme_cc_blocks": extreme_cc,
            "mi": round(mi, 1) if mi is not None else None, "risk_score": risk}


def _parse_arg(args, i):
    """解析单个参数，返回 (下一位置, 状态键, 状态值)。"""
    arg = args[i]
    if arg == "--top" and i + 1 < len(args):
        try:
            return i + 2, "top_n", max(1, int(args[i + 1]))
        except ValueError:
            return i + 2, "top_n", 20
    if arg == "--sort" and i + 1 < len(args):
        requested = args[i + 1]
        return i + 2, "sort_by", requested if requested in SORT_KEYS else "risk"
    if arg == "--target" and i + 1 < len(args):
        return i + 2, "target", args[i + 1]
    if arg == "--json":
        return i + 1, "output_json", True
    return i + 1, "", None


def _parse_args(args):
    """解析命令行参数。返回 (top_n, sort_by, targets, output_json)。"""
    state = {"top_n": 20, "sort_by": "risk", "targets": [], "output_json": False}
    i = 0
    while i < len(args):
        i, key, value = _parse_arg(args, i)
        if key == "target":
            state["targets"].append(value)
        elif key:
            state[key] = value
    return state["top_n"], state["sort_by"], state["targets"] or DEFAULT_TARGETS, state["output_json"]


def _print_summary(results, total_loc, total_blocks, total_high, total_extreme, avg_mi):
    """打印项目总览。"""
    print("=== 项目总览 ===")
    print(f"  文件数: {len(results)}")
    print(f"  总代码行数: {total_loc:,}")
    print(f"  总复杂度块: {total_blocks}")
    print(f"  高复杂度块 (CC>=10): {total_high}")
    print(f"  极高复杂度块 (CC>=20): {total_extreme}")
    mi_text = f"{avg_mi:.1f}" if avg_mi is not None else "无数据"
    print(f"  平均可维护性指数: {mi_text}  (满分100，<65 需关注)")


def _print_top(results, top_n, sort_by):
    """打印 Top 风险文件表。"""
    print(f"\n=== Top {top_n} 风险文件（按 {sort_by}）===\n")
    print(f"{'排名':>4}  {'风险分':>6}  {'行数':>6}  {'CC块':>5}  {'高CC':>5}  {'极CC':>5}  {'MI':>6}  文件")
    print("-" * 90)
    for i, r in enumerate(results[:top_n], 1):
        mi_text = f"{r['mi']:.1f}" if r["mi"] is not None else "N/A"
        print(f"{i:>4}  {r['risk_score']:>6.1f}  {r['loc']:>6}  {r['blocks']:>5}  "
              f"{r['high_cc_blocks']:>5}  {r['extreme_cc_blocks']:>5}  "
              f"{mi_text:>6}  {r['file']}")


def _write_json(results, total_loc, total_high, total_extreme, avg_mi):
    """输出 JSON 报告。"""
    out = ROOT / "code_fix_report" / "hotspot_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {"summary": {"file_count": len(results), "total_loc": total_loc,
                          "high_cc_blocks": total_high, "extreme_cc_blocks": total_extreme,
                          "avg_mi": round(avg_mi, 1)},
              "top_files": results[:100], "all_files": results}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\nJSON 报告已保存: {out}")


def _calc_totals(results):
    """汇总统计。返回 (总行数, 总块数, 高CC块, 极高CC块, 平均MI)。"""
    total_loc = sum(r["loc"] for r in results)
    total_blocks = sum(r["blocks"] for r in results)
    total_high = sum(r["high_cc_blocks"] for r in results)
    total_extreme = sum(r["extreme_cc_blocks"] for r in results)
    mi_values = [r["mi"] for r in results if r["mi"] is not None]
    avg_mi = sum(mi_values) / len(mi_values) if mi_values else None
    return total_loc, total_blocks, total_high, total_extreme, avg_mi


def main():
    args = sys.argv[1:]
    if any(a in ("-h", "--help", "help") for a in args):
        print(__doc__)
        sys.exit(0)
    top_n, sort_by, targets, output_json = _parse_args(args)

    print(f"分析中... 目标: {', '.join(targets)}")
    files = iter_py_files(targets)
    print(f"  共 {len(files)} 个 Python 文件\n")

    results = [r for f in files if (r := analyze_file(f))]
    if not results:
        print("没有可分析的文件")
        sys.exit(1)

    results.sort(key=SORT_KEYS.get(sort_by, SORT_KEYS["risk"]), reverse=True)

    total_loc, total_blocks, total_high, total_extreme, avg_mi = _calc_totals(results)

    _print_summary(results, total_loc, total_blocks, total_high, total_extreme, avg_mi)
    _print_top(results, top_n, sort_by)

    print("\n  风险分高 + MI低 = 优先重构目标")
    print("  体量大但复杂度低 = 可拆分，但不是最紧急")
    print("  体量小但复杂度极高 = 单个函数问题，改得快收益高")

    if output_json:
        _write_json(results, total_loc, total_high, total_extreme, avg_mi)


if __name__ == "__main__":
    main()
