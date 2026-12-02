"""
module_coupling.py — 模块内聚/耦合度量

用法：
  .runtime/python311_full/python.exe tools/arch_health/module_coupling.py [选项]

选项：
  --top N              显示前 N 个（默认 20）
  --sort risk          按风险分排序（默认）
  --sort instability   按不稳定度排序
  --sort cohesion      按内聚度排序
  --sort fanout        按对外依赖数排序
  --sort fanin         按被依赖数排序
  --package            显示包级（默认）
  --module             显示模块级（文件级，更细）
  --json               输出 JSON 到 code_fix_report/coupling_report.json

核心指标：
  - fan_in:    被多少其他包依赖（入度）
  - fan_out:   依赖了多少其他包（出度）
  - instability: 不稳定度 = fan_out / (fan_in + fan_out)
                 0 = 极稳定（大家都依赖它，它不依赖别人）
                 1 = 极不稳定（它依赖很多，没人依赖它）
  - cohesion_approx: 内聚度近似 = 内部引用数 / 符号数²
                 越高说明模块内部越"团结"，越低越像大杂烩
  - 风险评分:  不稳定度高 + 内聚度低 → 重点治理目标
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from _dep_graph import build_graph


def calc_risk_score(pkg_info: dict) -> float:
    """风险评分 = 不稳定度 × (1 - 内聚度)，越高越危险。"""
    inst = pkg_info["instability"]
    coh = min(pkg_info["cohesion_approx"], 1.0)
    return round(inst * (1.0 - coh), 3)


def print_package_report(packages: dict, top_n: int, sort_by: str):
    """包级报告。"""
    pkg_list = []
    for name, info in packages.items():
        info = dict(info, name=name, risk_score=calc_risk_score(info))
        pkg_list.append(info)

    if sort_by == "instability":
        pkg_list.sort(key=lambda x: x["instability"], reverse=True)
    elif sort_by == "cohesion":
        pkg_list.sort(key=lambda x: x["cohesion_approx"])
    elif sort_by == "fanout":
        pkg_list.sort(key=lambda x: x["fan_out_count"], reverse=True)
    elif sort_by == "fanin":
        pkg_list.sort(key=lambda x: x["fan_in_count"], reverse=True)
    elif sort_by == "risk":
        pkg_list.sort(key=lambda x: x["risk_score"], reverse=True)
    else:
        pkg_list.sort(key=lambda x: x["risk_score"], reverse=True)

    print(f"=== 包级内聚/耦合报告（共 {len(pkg_list)} 个包）===\n")
    print(f"{'排名':>4}  {'包名':<25} {'模块数':>6} {'入度':>4} {'出度':>4} {'不稳度':>6} {'内聚度':>7} {'风险分':>6}")
    print("-" * 80)
    for i, p in enumerate(pkg_list[:top_n], 1):
        print(f"{i:>4}  {p['name']:<25} {p['modules']:>6} {p['fan_in_count']:>4} "
              f"{p['fan_out_count']:>4} {p['instability']:>6.2f} {p['cohesion_approx']:>7.4f} {p['risk_score']:>6.3f}")

    print("\n=== 解读 ===")
    print("  不稳定度高 + 内聚度低 = \"大泥球\"模块，优先治理")
    print("  不稳定度低 + 入度高 = 核心基础设施，改动要谨慎")
    print("  不稳定度高 + 出度高 = 上层业务，变化频繁是正常的")


def print_module_report(modules: dict, top_n: int, sort_by: str):
    """模块级（文件级）报告。"""
    mod_list = []
    for name, info in modules.items():
        imp_count = len(info.get("imports", []))
        syms = info["symbol_count"]
        refs = info["internal_refs"]
        coh = refs / (syms * syms) if syms > 0 else 0.0
        mod_list.append({
            "name": name,
            "file": info["file"],
            "symbols": syms,
            "internal_refs": refs,
            "cohesion": round(coh, 4),
            "imports": imp_count,
        })

    if sort_by == "cohesion":
        mod_list.sort(key=lambda x: x["cohesion"])
    elif sort_by == "imports":
        mod_list.sort(key=lambda x: x["imports"], reverse=True)
    elif sort_by == "symbols":
        mod_list.sort(key=lambda x: x["symbols"], reverse=True)
    else:
        mod_list.sort(key=lambda x: x["symbols"], reverse=True)

    print(f"=== 模块级内聚/耦合报告（共 {len(mod_list)} 个模块）===\n")
    print(f"{'排名':>4}  {'模块':<45} {'符号数':>6} {'内部引用':>8} {'内聚度':>7} {'外部依赖':>6}")
    print("-" * 100)
    for i, m in enumerate(mod_list[:top_n], 1):
        print(f"{i:>4}  {m['name']:<45} {m['symbols']:>6} {m['internal_refs']:>8} "
              f"{m['cohesion']:>7.4f} {m['imports']:>6}")

    print("\n  内聚度低 + 符号数多 = 这个文件可能什么都干，考虑拆分")


def _parse_args(args):
    """解析命令行参数。返回 (top_n, sort_by, level, output_json)。"""
    top_n = 20
    sort_by = "risk"
    level = "package"
    output_json = False

    i = 0
    while i < len(args):
        if args[i] == "--top" and i + 1 < len(args):
            top_n = int(args[i + 1])
            i += 2
        elif args[i] == "--sort" and i + 1 < len(args):
            sort_by = args[i + 1]
            i += 2
        elif args[i] == "--module":
            level = "module"
            i += 1
        elif args[i] == "--package":
            level = "package"
            i += 1
        elif args[i] == "--json":
            output_json = True
            i += 1
        else:
            i += 1
    return top_n, sort_by, level, output_json


def _write_json(graph):
    """输出 JSON 报告。"""
    out_path = ROOT / "code_fix_report" / "coupling_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "summary": {
            "module_count": graph["module_count"],
            "package_count": graph["package_count"],
        },
        "packages": graph["packages"],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\nJSON 报告已保存: {out_path}")


def main():
    args = sys.argv[1:]
    if any(a in ("-h", "--help", "help") for a in args):
        print(__doc__)
        sys.exit(0)
    top_n, sort_by, level, output_json = _parse_args(args)

    print("正在构建依赖图...")
    graph = build_graph()
    print(f"  {graph['module_count']} 个模块，{graph['package_count']} 个包\n")

    if level == "package":
        print_package_report(graph["packages"], top_n, sort_by)
    else:
        print_module_report(graph["modules"], top_n, sort_by)

    if output_json:
        _write_json(graph)


if __name__ == "__main__":
    main()
