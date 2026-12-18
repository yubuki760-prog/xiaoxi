"""写作入口静态契约扫描：命令、CLI、GUI 挂载与打包依赖。

只读 AST/文本，不导入控制器、不创建 Tk、不访问项目数据。
退出码：0=必需项通过（可含待整合警告）；1=存在必需缺口；2=扫描器错误。
"""
from __future__ import annotations

import argparse
import ast
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COMMAND_SERVICE = ROOT / "core" / "writing_command_service.py"
CONTROLLER_ADAPTER = ROOT / "core" / "ai_controller_writing_entry_mixin.py"
CLI = ROOT / "core" / "writing_cli.py"
GUI = ROOT / "core" / "gui.py"
PACKAGING_ENTRY = ROOT / "packaging" / "xiaoxi_entry.py"
SPEC = ROOT / "packaging" / "xiaoxi.spec"

REQUIRED_CLI = {
    "projects", "project", "status", "next", "resume", "full",
    "stop", "audit", "export", "workpackage", "diagnostic", "help",
}
REQUIRED_HANDLERS = {
    "project.new", "writing.next", "writing.chapter", "writing.range",
    "writing.remaining", "writing.full", "writing.rewrite", "task.stop",
    "task.resume", "audit.full", "book.export", "workpackage.export", "results.show",
}
PACKAGING_MODULES = {
    "core.writing_cli", "core.writing_command_service", "core.writing_project_service",
    "core.writing_operation_lease", "core.startup_learning",
    "core.gui_writing_center", "core.gui_writing_center_mount",
    "core.gui_writing_center_actions", "core.writing_project_context",
    "core.writing_project_creation",
}


@dataclass
class Finding:
    severity: str
    surface: str
    code: str
    message: str


@dataclass
class ContractReport:
    ok: bool = True
    findings: list[Finding] = field(default_factory=list)
    commands: list[str] = field(default_factory=list)
    cli_commands: list[str] = field(default_factory=list)
    packaging_missing: list[str] = field(default_factory=list)

    def error(self, surface: str, code: str, message: str) -> None:
        self.ok = False
        self.findings.append(Finding("error", surface, code, message))

    def warning(self, surface: str, code: str, message: str) -> None:
        self.findings.append(Finding("warning", surface, code, message))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["errors"] = sum(item["severity"] == "error" for item in data["findings"])
        data["warnings"] = sum(item["severity"] == "warning" for item in data["findings"])
        return data


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _string_constants(node: ast.AST) -> set[str]:
    return {
        child.value for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
    }


def _registered_command_strings(tree: ast.Module) -> set[str]:
    values = _string_constants(tree)
    prefixes = {"project", "writing", "task", "audit", "book", "workpackage", "results", "diagnostic"}
    return {
        value for value in values
        if "." in value and value.split(".", 1)[0] in prefixes
    }


def _registered_calls(tree: ast.Module) -> set[str]:
    registered: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        first = node.args[0]
        if not isinstance(first, ast.Constant) or not isinstance(first.value, str):
            continue
        if isinstance(node.func, ast.Attribute) and node.func.attr == "register_handler":
            registered.add(first.value)
        if isinstance(node.func, ast.Name) and node.func.id == "CommandDescriptor":
            registered.add(first.value)
    return registered


def inspect_commands(report: ContractReport) -> None:
    tree = _tree(COMMAND_SERVICE)
    _registered_calls(tree)
    # 注册表 specs 是元组列表；收集其中形如 "domain.action" 的字符串。
    constants = _string_constants(tree)
    report.commands = sorted(_registered_command_strings(tree))
    expected = {
        "project.list", "project.switch", "diagnostic.copy", "task.decide_s2",
    } | REQUIRED_HANDLERS
    for command in sorted(expected):
        if command not in constants:
            report.error("command", "missing_registration", f"命令未注册: {command}")
    adapter_constants = _string_constants(_tree(CONTROLLER_ADAPTER))
    for command in sorted(REQUIRED_HANDLERS):
        if command not in adapter_constants:
            report.error("handler", "missing_handler", f"控制器缺少命令映射: {command}")
    if "task.decide_s2" not in adapter_constants:
        report.warning("handler", "s2_pending", "task.decide_s2 尚无控制器处理器，S2 决策未闭环")


def _parser_uses_name(node: ast.AST, name: str) -> bool:
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    if node.func.attr != "add_parser" or not node.args:
        return False
    first = node.args[0]
    return isinstance(first, ast.Name) and first.id == name


def _dynamic_loop_commands(node: ast.For) -> set[str]:
    if not isinstance(node.target, ast.Name) or not isinstance(node.iter, ast.Tuple):
        return set()
    if not any(_parser_uses_name(child, node.target.id) for child in ast.walk(node)):
        return set()
    return {
        item.value for item in node.iter.elts
        if isinstance(item, ast.Constant) and isinstance(item.value, str)
    }


def _static_parser_name(node: ast.AST) -> str:
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return ""
    if node.func.attr != "add_parser" or not node.args:
        return ""
    first = node.args[0]
    return first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else ""


def _cli_parser_commands(tree: ast.Module) -> set[str]:
    commands: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.For):
            commands.update(_dynamic_loop_commands(node))
        name = _static_parser_name(node)
        if name:
            commands.add(name)
    return commands


def inspect_cli(report: ContractReport) -> None:
    tree = _tree(CLI)
    actual = _cli_parser_commands(tree)
    report.cli_commands = sorted(REQUIRED_CLI & actual)
    for command in sorted(REQUIRED_CLI - actual):
        report.error("cli", "missing_command", f"CLI 缺少命令: {command}")
    source = CLI.read_text(encoding="utf-8")
    if "EOFError" not in source or "return EXIT_OK" not in source:
        report.error("cli", "eof_loop", "REPL 未显式处理 EOF/返回码")


def _symbol_names(tree: ast.AST) -> set[str]:
    names = _string_constants(tree)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        if isinstance(node, ast.Attribute):
            names.add(node.attr)
    return names


def _hotkey_integrated(paths: tuple[Path, ...]) -> bool:
    for path in paths:
        if not path.is_file():
            continue
        names = _symbol_names(_tree(path))
        if "open_writing_center" in names or "_request_writing_center" in names:
            return True
    return False


def _packaging_findings(report: ContractReport, spec: str) -> None:
    dynamic = 'for pkg in ("core", "shared", "plugins")' in spec
    if dynamic:
        return
    for module in sorted(PACKAGING_MODULES):
        if module not in spec:
            report.packaging_missing.append(module)
            report.error("packaging", "missing_hiddenimport", f"spec 未包含: {module}")


def _integration_warnings(report: ContractReport) -> None:
    surfaces = (
        ("tray", (ROOT / "xiaoxi_background_agent.py",)),
        ("hotkey", (GUI, ROOT / "core" / "hotkey_manager.py")),
    )
    for surface, paths in surfaces:
        integrated = any(
            path.is_file() and bool(
                {"open_writing_center", "_open_writing_center", "_request_writing_center"}
                & _symbol_names(_tree(path))
            )
            for path in paths
        )
        if not integrated:
            report.warning(surface, "not_integrated", f"{surface} 尚未接入写作中心；不得宣称该入口完成")


def inspect_gui_and_packaging(report: ContractReport) -> None:
    gui = GUI.read_text(encoding="utf-8")
    if "open_writing_center" not in gui or "mount_writing_center" not in gui:
        report.error("gui", "missing_mount", "主窗口未挂载写作中心")
    packaging = PACKAGING_ENTRY.read_text(encoding="utf-8")
    if 'sys.argv[1] == "writing"' not in packaging:
        report.error("packaging", "missing_cli_route", "打包入口未路由 writing 命令")
    _packaging_findings(report, SPEC.read_text(encoding="utf-8"))
    _integration_warnings(report)


def audit(root: Path = ROOT) -> dict[str, Any]:
    global ROOT, COMMAND_SERVICE, CONTROLLER_ADAPTER, CLI, GUI, PACKAGING_ENTRY, SPEC
    if root != ROOT:
        ROOT = root
        COMMAND_SERVICE = root / "core" / "writing_command_service.py"
        CONTROLLER_ADAPTER = root / "core" / "ai_controller_writing_entry_mixin.py"
        CLI = root / "core" / "writing_cli.py"
        GUI = root / "core" / "gui.py"
        PACKAGING_ENTRY = root / "packaging" / "xiaoxi_entry.py"
        SPEC = root / "packaging" / "xiaoxi.spec"
    report = ContractReport()
    inspect_commands(report)
    inspect_cli(report)
    inspect_gui_and_packaging(report)
    return report.to_dict()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="写作中心入口契约扫描")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--output", type=Path, help="可选报告输出路径")
    args = parser.parse_args(argv)
    try:
        report = audit()
    except (OSError, SyntaxError) as exc:
        print(f"ENTRY-CONTRACT-ERROR: {type(exc).__name__}: {exc}")
        return 2
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if args.json:
        print(payload)
    else:
        print(f"ENTRY-CONTRACT errors={report['errors']} warnings={report['warnings']}")
        for item in report["findings"]:
            print(f"[{item['severity']}] {item['surface']}.{item['code']}: {item['message']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
