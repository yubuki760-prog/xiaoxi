"""
arch_drift.py — 架构漂移检测

用法：
  .runtime/python311_full/python.exe tools/arch_health/arch_drift.py snapshot [名字]
  .runtime/python311_full/python.exe tools/arch_health/arch_drift.py diff <快照1> <快照2>
  .runtime/python311_full/python.exe tools/arch_health/arch_drift.py list

快照位置: code_fix_report/arch_snapshots/
漂移 = "之前没有的依赖关系现在出现了"，即架构腐烂的信号。
"""

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SNAP_DIR = ROOT / "code_fix_report" / "arch_snapshots"

sys.path.insert(0, str(Path(__file__).parent))
from _cli_common import (  # noqa: E402, RUF100  # 同目录脚本模块，运行时经 sys.path 注入可解析
    list_snapshots,
    load_snapshot,
    run_cli,
)
from _dep_graph import build_graph  # noqa: E402, RUF100  # 同目录脚本模块，运行时经 sys.path 注入可解析


def cmd_snapshot(args):
    name = args[0] if args else "snapshot"
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    fname = f"{ts}_{name}.json"
    print("正在构建依赖图...")
    g = build_graph()
    snap = {"timestamp": ts, "name": name,
            "graph_version": g.get("graph_version", 1),
            "resolution": g.get("resolution", "package-v1"),
            "summary": {"modules": g["module_count"], "packages": g["package_count"]},
            "packages": {}}
    for pkg, info in g["packages"].items():
        snap["packages"][pkg] = {
            "modules": info["modules"], "symbols": info["symbols"],
            "fan_in": info["fan_in"], "fan_out": info["fan_out"],
            "instability": info["instability"]}
    snap["module_imports"] = {}
    for mod, info in g["modules"].items():
        if info["imports"]:
            snap["module_imports"][mod] = [t for t, _ in info["imports"]]
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    out = SNAP_DIR / fname
    with open(out, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
    print(f"快照已保存: {out}")
    print(f"  {g['module_count']} 模块，{g['package_count']} 包")


def _find_snap(name):
    p = Path(name)
    if p.is_file():
        return p
    if SNAP_DIR.is_dir():
        matches = sorted(SNAP_DIR.glob(f"*{name}*.json"))
        if matches:
            return matches[-1]
    msg = f"找不到快照: {name}"
    raise FileNotFoundError(msg)


def _load_snaps(args):
    """读取两个快照并返回其数据。"""
    if len(args) < 2:
        print("用法: diff <快照1> <快照2>")
        sys.exit(1)
    s1 = json.loads(_find_snap(args[0]).read_text(encoding="utf-8"))
    s2 = json.loads(_find_snap(args[1]).read_text(encoding="utf-8"))
    return s1, s2


def _print_instability_table(p1, p2):
    """输出包级不稳定度变化表。"""
    print("\n=== 包级不稳定度变化 ===\n")
    print(f"{'包名':<20} {'不稳1':>8} {'不稳2':>8} {'Δ':>8} {'Δ入度':>7} {'Δ出度':>7}")
    print("-" * 65)
    changed = False
    for pkg in sorted(set(p1) | set(p2)):
        i1 = p1.get(pkg, {}).get("instability", 0)
        i2 = p2.get(pkg, {}).get("instability", 0)
        d = round(i2 - i1, 3)
        fi_delta = (len(p2.get(pkg, {}).get("fan_in", []))
                    - len(p1.get(pkg, {}).get("fan_in", [])))
        fo_delta = (len(p2.get(pkg, {}).get("fan_out", []))
                    - len(p1.get(pkg, {}).get("fan_out", [])))
        if d or fi_delta or fo_delta:
            changed = True
            print(f"{pkg:<20} {i1:>8.2f} {i2:>8.2f} {d:>+8.3f} "
                  f"{fi_delta:>+7} {fo_delta:>+7}")
    if not changed:
        print("  （无变化）")


def _diff_fan(p1, p2, key):
    """收集 p2 相对 p1 新增的包级依赖对。"""
    added = []
    for pkg in p2:
        new = set(p2[pkg].get(key, [])) - set(p1.get(pkg, {}).get(key, []))
        added.extend((pkg, dep) for dep in sorted(new))
    return added


def _diff_imports(m1, m2):
    """收集 m2 相对 m1 新增的模块级 import 对。"""
    added = []
    for mod in m2:
        new = set(m2.get(mod, [])) - set(m1.get(mod, []))
        added.extend((mod, dep) for dep in sorted(new))
    return added


def _print_new_deps(p1, p2):
    """输出新增的包级依赖（架构漂移）。"""
    print("\n=== 新增的包级依赖（架构漂移） ===\n")
    new_deps = _diff_fan(p1, p2, "fan_out")
    if not new_deps:
        print("  无新增依赖 — 架构稳定 ✅")
        return
    for src, dst in new_deps:
        print(f"  ❗ {src} → {dst}")
    print(f"\n  共 {len(new_deps)} 个新增依赖关系")
    print("  建议检查：这些新增依赖是否符合分层契约？")


def _print_removed(p1, p2):
    """输出移除的依赖（架构改善）。"""
    removed = _diff_fan(p2, p1, "fan_out")
    if not removed:
        return
    print("\n=== 移除的依赖（架构改善） ===")
    for src, dst in removed:
        print(f"  ✅ {src} → {dst}")


def _print_module_imports(m1, m2):
    """输出细粒度新增模块级 import（前 20 条）。"""
    new_mod = _diff_imports(m1, m2)
    if not new_mod:
        return
    print("\n=== 细粒度：新增的模块级 import（前 20 条） ===\n")
    for src, dst in new_mod[:20]:
        print(f"  {src} → import {dst}")
    if len(new_mod) > 20:
        print(f"  ... 还有 {len(new_mod) - 20} 条")


def cmd_diff(args):
    s1, s2 = _load_snaps(args)
    print("=== 架构漂移对比 ===\n")
    print(f"  快照1: {s1['timestamp']} - {s1['summary']['modules']} 模块")
    print(f"  快照2: {s2['timestamp']} - {s2['summary']['modules']} 模块")
    v1, v2 = s1.get("graph_version", 1), s2.get("graph_version", 1)
    if v1 != v2:
        print(f"  ⚠️ 图口径不同（v{v1} → v{v2}）：以下差异可能主要来自解析器升级，"
              "不能直接解释为代码架构漂移；请在同版本快照间比较。")
    p1, p2 = s1["packages"], s2["packages"]
    _print_instability_table(p1, p2)
    _print_new_deps(p1, p2)
    _print_removed(p1, p2)
    _print_module_imports(s1.get("module_imports", {}), s2.get("module_imports", {}))


def cmd_list(args):
    def _render(s):
        data = load_snapshot(s, "summary")
        sm = data.get("summary", {})
        print(f"  {s.stem:40s}  {sm.get('modules', 0)} 模块 / {sm.get('packages', 0)} 包")

    list_snapshots(SNAP_DIR, _render)


COMMANDS = {"snapshot": cmd_snapshot, "diff": cmd_diff, "list": cmd_list}


if __name__ == "__main__":
    run_cli(COMMANDS, __doc__)
