#!/usr/bin/env python3
"""迁移期架构依赖契约：只阻断新增非法依赖，存量按精确边例外。

规则不是“core 整包豁免”：每条基线都是 source -> target 的模块级边。
本工具只做静态检查，不修改代码，也不把动态 import 当作已验证调用。
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ARCH_DIR = Path(__file__).resolve().parent
if str(ARCH_DIR) not in sys.path:
    sys.path.insert(0, str(ARCH_DIR))
from _dep_graph import build_graph  # noqa: E402,RUF100

DEFAULT_BASELINE = ARCH_DIR / "architecture_baseline.json"
PLATFORM_MODULES = {
    "core.config", "core.paths", "core.log_compat", "core.log_mixin",
    "core.logger", "core.unified_logger", "core.safe_io", "core.safe_utils",
    "core.safe_exceptions", "core.json_utils", "core.atomic_write",
    "core.callback_utils", "core.constants", "core.time_service",
}
BUSINESS_PREFIXES = (
    "core.ai_controller", "core.outline", "core.chapter", "core.plot_",
    "core.setting_", "core.quality_", "core.project_", "core.user_demand",
    "core.writing_", "core.reader_", "core.narrative_", "core.opening_",
)
INTEGRATION_PREFIXES = (
    "core.stock_", "core.self_", "core.evolution_", "core.self_learning",
    "core.learning_engine", "core.learning_loop", "core.learning_context",
    "core.news_learning_", "core.video_watching_", "core.code_executor",
    "core.macro_", "core.hotkey_", "core.plugin_", "core.idle_learning_",
)
ENTRY_PREFIXES = ("main", "core.gui", "launcher.", "packaging.", "plugins.")
CONTROLLER_PREFIXES = ("core.ai_controller",)
APPLICATION_SUFFIXES = (
    "_application_service", "_application_services", "_service",
)


def _is_platform(module: str) -> bool:
    return module in PLATFORM_MODULES or module.startswith("shared.")


def _is_business(module: str) -> bool:
    return module.startswith(BUSINESS_PREFIXES)


def _is_integration(module: str) -> bool:
    if module == "core.learning_context_port":
        return False
    return module.startswith(INTEGRATION_PREFIXES)


def _is_controller(module: str) -> bool:
    return module.startswith(CONTROLLER_PREFIXES)


def _is_entry(module: str) -> bool:
    return module == "main" or module.startswith(ENTRY_PREFIXES)


def _is_application(module: str) -> bool:
    if module.startswith(("application.", "integrations.")) or _is_integration(module):
        return False
    stem = module.rsplit(".", 1)[-1]
    return stem.endswith(APPLICATION_SUFFIXES)


def _logical_layer(module: str) -> str:
    if module.startswith("application.") or _is_application(module):
        return "application"
    if module.startswith("domain."):
        return "domain"
    if module.startswith("adapters."):
        return "adapters"
    if module.startswith("integrations.") or _is_integration(module):
        return "integration"
    if _is_entry(module):
        return "entry"
    if _is_platform(module):
        return "platform"
    if _is_controller(module):
        return "controller"
    return "legacy_core"


def _violation(code: str, source: str, target: str, reason: str) -> dict:
    return {"code": code, "source": source, "target": target, "reason": reason}


def _edge_rule(
    code: str, reason: str,
    predicate: Callable[[str, str, str, str], bool],
) -> tuple[str, str, Callable[[str, str, str, str], bool]]:
    return code, reason, predicate


def _platform_business(source: str, target: str, source_layer: str, target_layer: str) -> bool:
    del source_layer, target_layer
    return _is_platform(source) and _is_business(target)


def _domain_inward(source: str, target: str, source_layer: str, target_layer: str) -> bool:
    del source, target
    return source_layer == "domain" and target_layer in {
        "application", "entry", "integration", "adapters", "controller",
    }


RULES = (
    _edge_rule("integration-to-controller",
               "外围能力不得依赖上帝控制器或其内部 mixin；改用窄应用接口/事件",
               lambda s, t, sl, tl: _is_integration(s) and _is_controller(t)),
    _edge_rule("platform-to-business",
               "稳定底座不得反向依赖业务/控制器", _platform_business),
    _edge_rule("application-to-entry",
               "应用服务不得依赖 GUI/启动器/插件入口",
               lambda s, t, sl, tl: sl == "application" and tl == "entry"),
    _edge_rule("domain-inward-boundary",
               "领域规则不得依赖应用编排、入口、控制器或具体适配器", _domain_inward),
    _edge_rule("controller-to-integration",
               "控制器及其内部 mixin 不得新增对具体外围实现的直接依赖；由组装根注入",
               lambda s, t, sl, tl: _is_controller(s) and _is_integration(t)),
    _edge_rule("entry-bypasses-application",
               "入口应调用应用服务，不得直接绕过编排修改领域状态",
               lambda s, t, sl, tl: sl == "entry" and tl == "domain"),
)


def check_edge(source: str, target: str) -> dict | None:
    """返回单条非法依赖；合法返回 None。"""
    source_layer = _logical_layer(source)
    target_layer = _logical_layer(target)
    for code, reason, predicate in RULES:
        if predicate(source, target, source_layer, target_layer):
            return _violation(code, source, target, reason)
    return None


def _exception_key(item: dict) -> tuple[str, str, str]:
    return item["code"], item["source"], item["target"]


def load_baseline(path: Path = DEFAULT_BASELINE) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    exceptions = data.get("exceptions", [])
    required = {"code", "source", "target", "reason", "exit_task"}
    for item in exceptions:
        missing = required - set(item)
        if missing:
            message = f"架构例外缺字段 {sorted(missing)}: {item}"
            raise ValueError(message)
    return exceptions


def _collect_violations(graph: dict) -> list[dict]:
    violations = []
    for source, info in graph.get("modules", {}).items():
        for target, _kind in info.get("imports", []):
            violation = check_edge(source, target)
            if violation:
                violations.append(violation)
    return violations


def evaluate(graph: dict, baseline: list[dict]) -> dict:
    """评估图；精确匹配的旧例外只计数，不在基线中的违例阻断。"""
    baseline_keys = {_exception_key(item) for item in baseline}
    violations = _collect_violations(graph)
    new_violations = [
        item for item in violations if _exception_key(item) not in baseline_keys
    ]
    baseline_violations = [
        item for item in violations if _exception_key(item) in baseline_keys
    ]
    return {
        "graph_version": graph.get("graph_version", 1),
        "rule_count": 6,
        "violation_count": len(violations),
        "new_violation_count": len(new_violations),
        "baseline_violation_count": len(baseline_violations),
        "new_violations": sorted(new_violations, key=lambda x: (x["code"], x["source"], x["target"])),
        "baseline_violations": sorted(baseline_violations, key=lambda x: (x["code"], x["source"], x["target"])),
    }


def _function_assignments(tree: ast.AST) -> list[ast.Assign]:
    functions = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    return [
        child for function in functions for child in ast.walk(function)
        if isinstance(child, ast.Assign)
    ]


def find_runtime_class_patches(root: Path = ROOT) -> list[dict]:
    """禁止状态同步/控制器通过 __class__ 动态替换注入属性。

    interface_adapter 的通用接口适配不属于状态同步 patch，按文件显式排除；
    其余 core 文件发现即报告，避免换一个模块继续做同类隐式魔法。
    """
    excluded = {"core/interface_adapter.py"}
    findings = []
    for path in sorted((root / "core").rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        if relative in excluded:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
        assignments = _function_assignments(tree)
        findings.extend({
            "code": "runtime-class-patch",
            "source": relative,
            "line": child.lineno,
            "reason": "状态/能力注入不得运行时替换 __class__；改用显式 property/委托",
        } for child in assignments for target in child.targets
            if isinstance(target, ast.Attribute) and target.attr == "__class__")
    return findings


def render_markdown(report: dict) -> str:
    lines = [
        "# 架构依赖契约检查", "",
        f"- 规则数：{report['rule_count']}",
        f"- 非法边总计：{report['violation_count']}",
        f"- 基线例外：{report['baseline_violation_count']}",
        f"- 新增非法边：{report['new_violation_count']}", "",
    ]
    if report["new_violations"]:
        lines += ["## 新增违例", "", "| 规则 | 来源 | 目标 | 原因 |", "| --- | --- | --- | --- |"]
        lines += [
            f"| `{item['code']}` | `{item['source']}` | `{item['target']}` | {item['reason']} |"
            for item in report["new_violations"]
        ]
    if report["baseline_violations"]:
        lines += ["", "## 存量例外（只报告，不阻断）", ""]
        lines += [
            f"- `{item['code']}` `{item['source']}` → `{item['target']}`"
            for item in report["baseline_violations"]
        ]
    return "\n".join(lines) + "\n"


def write_baseline(report: dict, path: Path) -> None:
    items = report.get("violations") or (
        report["new_violations"] + report["baseline_violations"]
    )
    exceptions = [
        {
            **item,
            "reason": "迁移期存量例外：待对应责任域收敛，不能作为新依赖模板",
            "exit_task": "Task 17/18",
        }
        for item in items
    ]
    payload = {
        "schema_version": 1,
        "note": "精确模块边例外；新增同规则边不会被豁免。每条例外必须在对应迁移任务中消减。",
        "exceptions": sorted(exceptions, key=lambda x: (x["code"], x["source"], x["target"])),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查迁移期架构依赖契约")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    parser.add_argument("--json", default="")
    parser.add_argument("--update-baseline", action="store_true",
                        help="显式把当前非法边登记为存量例外；不得用于掩盖新增问题")
    args = parser.parse_args(argv)
    baseline_path = Path(args.baseline)
    baseline = load_baseline(baseline_path)
    graph = build_graph()
    report = evaluate(graph, baseline)
    report["runtime_class_patches"] = find_runtime_class_patches()
    if args.update_baseline:
        # 更新时使用空基线重扫，确保写入的是当前全部精确边。
        report = evaluate(graph, [])
        write_baseline(report, baseline_path)
        print(f"BASELINE-UPDATED {baseline_path} exceptions={report['violation_count']}")
        return 0
    print(render_markdown(report))
    if report["runtime_class_patches"]:
        print("\n## 运行时 __class__ patch（阻断）")
        for item in report["runtime_class_patches"]:
            print(f"- {item['source']}:{item['line']} {item['reason']}")
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if report["new_violation_count"] or report["runtime_class_patches"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
