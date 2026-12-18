"""
trend_tracker.py — 技术债务趋势追踪

用法：
  .runtime/python311_full/python.exe tools/arch_health/trend_tracker.py snapshot [名字]
  .runtime/python311_full/python.exe tools/arch_health/trend_tracker.py diff <快照1> <快照2>
  .runtime/python311_full/python.exe tools/arch_health/trend_tracker.py list

从 code_quality_report.json 提取指标，存快照，对比趋势。
趋势比单点更重要 —— 看"问题在变多还是变少"。
"""

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
REPORT = ROOT / "code_fix_report" / "code_quality_report.json"
SNAP_DIR = ROOT / "code_fix_report" / "trend_snapshots"

sys.path.insert(0, str(Path(__file__).parent))
from _cli_common import (  # 同目录脚本模块，运行时经 sys.path 注入可解析
    list_snapshots,
    load_snapshot,
    run_cli,
)

TRACKED = {
    "ruff": "total", "vulture": "total", "pylint": "total",
    "deadcode": "total", "complexipy": "total", "refurb": "total",
    "wemake": "total", "bandit": "total", "detect-secrets": "total",  # pragma: allowlist secret - 指标名
    "dlint": "total", "mypy": "total", "pyright": "total",
    "basedpyright": "total", "ty": "total", "pyrefly": "total",
    "interrogate": "percent", "codespell": "total",
    "deptry": "total", "pipdeptree": "total",
}

CATEGORIES = {
    "静态质量": ["ruff", "vulture", "radon.cc_high", "pylint", "deadcode", "complexipy", "refurb", "wemake"],
    "安全": ["bandit", "detect-secrets", "dlint"],
    "类型": ["mypy", "pyright", "basedpyright", "ty", "pyrefly"],
    "文档": ["interrogate", "codespell"],
    "依赖": ["deptry", "pipdeptree"],
}


def _extract(report):
    tools = report.get("tools", {})
    m = {}
    for key, vk in TRACKED.items():
        td = tools.get(key, {})
        if not td.get("available", True):
            m[key] = None
            continue
        m[key] = td.get(vk, 0)
    # radon 单独处理
    rd = tools.get("radon", {})
    if rd.get("available", True):
        m["radon.cc_high"] = rd.get("high_complexity_count", 0)
    else:
        m["radon.cc_high"] = None
    return m


def cmd_snapshot(args):
    if not REPORT.is_file():
        print(f"错误: 找不到扫描器报告 {REPORT}")
        print("请先跑一次代码质量扫描器")
        sys.exit(1)
    name = args[0] if args else "snapshot"
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    metrics = _extract(report)
    snap = {"timestamp": ts, "name": name,
            "scan_summary": report.get("summary", {}), "metrics": metrics}
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    out = SNAP_DIR / f"{ts}_{name}.json"
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"快照已保存: {out}")
    active = sum(1 for v in metrics.values() if v is not None)
    print(f"  追踪指标: {active} 个")


def _find(name):
    p = Path(name)
    if p.is_file():
        return p
    if SNAP_DIR.is_dir():
        ms = sorted(SNAP_DIR.glob(f"*{name}*.json"))
        if ms:
            return ms[-1]
    msg = f"找不到快照: {name}"
    raise FileNotFoundError(msg)


def _fmt(v, is_float):
    """格式化指标值。"""
    return f"{v:.2f}" if is_float else str(v)


def _diff_row(k, v1, v2):
    """计算单指标差异行。返回 None 或 (d, v1s, v2s, sign, icon, hi)。"""
    if v1 is None or v2 is None:
        return None
    hi = k != "interrogate"
    is_float = isinstance(v1, float) or isinstance(v2, float)
    d = round(v2 - v1, 2) if is_float else v2 - v1
    if d > 0:
        sign = f"+{d}"
        icon = "🔴" if hi else "🟢"
    elif d < 0:
        sign = str(d)
        icon = "🟢" if hi else "🔴"
    else:
        sign = "0"
        icon = " "
    return d, _fmt(v1, is_float), _fmt(v2, is_float), sign, icon, hi


def _print_category(cat, keys, m1, m2, increased, decreased):
    """输出单类别指标变化表，收集变好/变差清单，返回本类别净变化。"""
    print(f"--- {cat} ---")
    print(f"  {'指标':<18} {'快照1':>10} {'快照2':>10} {'变化':>10}")
    print(f"  {'-' * 50}")
    total = 0
    for k in keys:
        row = _diff_row(k, m1.get(k), m2.get(k))
        if row is None:
            continue
        d, v1s, v2s, sign, icon, hi = row
        if d > 0:
            increased.append((k, d))
        elif d < 0:
            decreased.append((k, d))
        if hi:
            total += d
        print(f"  {icon} {k:<16} {v1s:>10} {v2s:>10} {sign:>10}")
    print()
    return total


def _print_summary(total_delta, increased, decreased):
    """输出对比总结段。"""
    print("=== 总结 ===")
    print(f"  指标变差: {len(increased)} 项")
    print(f"  指标变好: {len(decreased)} 项")
    if total_delta > 0:
        print(f"  总体趋势: 📈 债务增长（净增约 {total_delta}）")
    elif total_delta < 0:
        print(f"  总体趋势: 📉 债务减少（净减约 {abs(total_delta)}）")
    else:
        print("  总体趋势: ➡️  基本持平")
    if increased:
        print("\n  重点关注（新增最多 Top 5）:")
        for k, d in sorted(increased, key=lambda x: x[1], reverse=True)[:5]:
            print(f"    +{d}  {k}")


def cmd_diff(args):
    if len(args) < 2:
        print("用法: diff <快照1> <快照2>")
        sys.exit(1)
    s1 = json.loads(_find(args[0]).read_text(encoding="utf-8"))
    s2 = json.loads(_find(args[1]).read_text(encoding="utf-8"))
    m1, m2 = s1["metrics"], s2["metrics"]
    print("=== 技术债务趋势对比 ===\n")
    print(f"  快照1: {s1['timestamp']}")
    print(f"  快照2: {s2['timestamp']}\n")
    increased, decreased = [], []
    total_delta = 0
    for cat, keys in CATEGORIES.items():
        total_delta += _print_category(cat, keys, m1, m2, increased, decreased)
    _print_summary(total_delta, increased, decreased)


def cmd_list(args):
    def _render(s):
        d = load_snapshot(s, "metrics")
        metrics = d.get("metrics", {})
        a = sum(1 for v in metrics.values() if v is not None)
        print(f"  {s.stem:40s}  {a} 指标")

    list_snapshots(SNAP_DIR, _render)


COMMANDS = {"snapshot": cmd_snapshot, "diff": cmd_diff, "list": cmd_list}


if __name__ == "__main__":
    run_cli(COMMANDS, __doc__)
