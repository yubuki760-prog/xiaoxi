"""筱溪项目地毯式静态扫描脚本。

扫描项目源码，不扫描 .venv、build/dist、小说产物、运行日志和缓存目录。
输出 Markdown 报告到用户工作目录。
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import tokenize
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "code_fix_report" / "carpet_code_scan_report.md"
JSON_REPORT = ROOT / "code_fix_report" / "carpet_code_scan_report.json"

EXCLUDE_DIRS = {
    ".git", ".venv", "venv", "build", "dist", "__pycache__", ".pytest_cache",
    "novel_projects", "task_tracking", "reasoning_logs", "log_archive",
    "learning_resources", "learning_plans", "data", "knowledge_base",
    ".uploads",
    # 环境漂移修复（2026-10-05）：这两处不是项目源码，曾致扫描 25635 个
    # .py 超出总闸 600s 上限（backup_files 19915 个备份副本 + .runtime
    # 5080 个解释器/依赖文件），backup_files 还随 CoreFortress 每日快照持续增长。
    # 备份副本与解释器排除后扫描真实源码，与本脚本"扫描项目源码"的定位一致。
    "backup_files", ".runtime", "test_output", "code_fix_report",
    # 2026-10-12 同类排除：test_output/_llamacpp_sdist 是用户解压的 llama.cpp
    # 第三方源码包（非项目源码），其中 RPM *.srpm.spec 被误当 PyInstaller spec
    # 解析、pyrightconfig/tsconfig 为带注释的 JSON5 致 json_parse ERROR=4 误报。
    "_llamacpp_sdist",
}

CODE_SUFFIXES = {".py", ".spec"}
TEXT_SUFFIXES = {".py", ".spec", ".json", ".md", ".txt", ".yml", ".yaml", ".toml"}


@dataclass
class Finding:
    severity: str
    category: str
    file: str
    line: int
    message: str
    snippet: str = ""


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except Exception:
        return str(path)


def should_skip(path: Path) -> bool:
    parts = set(path.relative_to(ROOT).parts) if path.is_relative_to(ROOT) else set(path.parts)
    return bool(parts & EXCLUDE_DIRS)


def iter_files(suffixes: set[str]):
    # 用 os.walk 剪枝排除目录（而非 rglob 先遍历后过滤）：
    #   1. 真正跳过 backup_files/.runtime 等大目录，避免无谓遍历与超时；
    #   2. onerror 容忍不可访问的目录（如损坏的快照残留项），单点异常不中断整轮扫描。
    for dirpath, dirnames, filenames in os.walk(ROOT, onerror=_ignore_walk_error):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            if should_skip(path):
                continue
            if path.suffix.lower() in suffixes:
                yield path


def _ignore_walk_error(_exc: OSError) -> None:
    """os.walk 遍历遇到不可访问目录时的回调：跳过即可，不抛出。"""


def add(findings: list[Finding], severity: str, category: str, path: Path, line: int, message: str, snippet: str = ""):
    findings.append(Finding(severity, category, rel(path), line, message, snippet.strip()[:240]))


class AstScanner(ast.NodeVisitor):
    def __init__(self, path: Path, source: str, findings: list[Finding]):
        self.path = path
        self.source = source
        self.findings = findings
        self.scope_stack: list[str] = []
        self.functions_by_scope: dict[str, Counter[str]] = defaultdict(Counter)

    def _scope(self) -> str:
        return ".".join(self.scope_stack) or "<module>"

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef):
        scope = self._scope()
        self.functions_by_scope[scope][node.name] += 1
        if self.functions_by_scope[scope][node.name] > 1:
            add(self.findings, "WARN", "duplicate_function", self.path, node.lineno, f"同一作用域重复定义函数/方法：{scope}.{node.name}")
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            add(self.findings, "INFO", "empty_function", self.path, node.lineno, f"函数只有 pass：{node.name}")
        self.scope_stack.append(node.name)
        self.generic_visit(node)
        self.scope_stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self.visit_FunctionDef(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        scope = self._scope()
        self.functions_by_scope[scope][node.name] += 1
        self.scope_stack.append(node.name)
        self.generic_visit(node)
        self.scope_stack.pop()

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if node.type is None:
            add(self.findings, "WARN", "bare_except", self.path, node.lineno, "发现 bare except，可能吞掉 KeyboardInterrupt/SystemExit")
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            add(self.findings, "WARN", "silent_except_pass", self.path, node.lineno, "异常处理只有 pass，可能吞掉真实错误")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        name = ""
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            name = node.func.attr
            owner = node.func.value
            if isinstance(owner, ast.Name):
                name = f"{owner.id}.{name}"
        if name in {"breakpoint", "pdb.set_trace"}:
            add(self.findings, "ERROR", "debug_breakpoint", self.path, node.lineno, f"残留调试断点：{name}")
        if name == "input":
            add(self.findings, "WARN", "input_call", self.path, node.lineno, "发现 input()，打包/GUI/子进程环境可能导致 lost sys.stdin")
        if name in {"eval", "exec"}:
            rel_path = rel(self.path)
            if rel_path in {"core/action_executor.py", "core/code_executor.py"}:
                add(self.findings, "INFO", "controlled_dynamic_exec", self.path, node.lineno, f"受控代码执行器使用动态执行：{name}")
            else:
                add(self.findings, "WARN", "dynamic_exec", self.path, node.lineno, f"发现动态执行：{name}")
        self.generic_visit(node)


def scan_python(path: Path, findings: list[Finding]):
    try:
        data = path.read_bytes()
    except Exception as exc:
        add(findings, "ERROR", "read_error", path, 0, f"读取失败：{exc}")
        return

    try:
        source = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        add(findings, "ERROR", "encoding", path, exc.start, f"非 UTF-8 或编码异常：{exc}")
        return

    _check_tokenization(path, findings)

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        add(findings, "ERROR", "syntax", path, exc.lineno or 0, f"语法错误：{exc.msg}", exc.text or "")
        return

    scanner = AstScanner(path, source, findings)
    scanner.visit(tree)

    _scan_source_lines(path, source, findings)


def _check_tokenization(path: Path, findings: list[Finding]) -> None:
    """tokenize 能更准确捕获缩进/Tab 混用。"""
    try:
        with path.open("rb") as handle:
            list(tokenize.tokenize(handle.readline))
    except (tokenize.TokenError, IndentationError, TabError) as exc:
        line = getattr(exc, "lineno", 0) or (exc.args[1][0] if len(exc.args) > 1 and isinstance(exc.args[1], tuple) else 0)
        add(findings, "ERROR", "tokenize_or_indent", path, int(line or 0), f"分词/缩进错误：{exc}")


def _scan_source_lines(path: Path, source: str, findings: list[Finding]) -> None:
    lines = source.splitlines()
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        leading = line[: len(line) - len(line.lstrip(" \t"))]
        if " " in leading and "\t" in leading:
            add(findings, "WARN", "mixed_indent", path, idx, "同一缩进前缀混用空格和 Tab", line)
        if re.match(r"^(<<<<<<<|=======\s*$|>>>>>>>)", line):
            add(findings, "ERROR", "merge_conflict", path, idx, "发现 Git 冲突标记", line)
        if "TODO" in line or "FIXME" in line:
            add(findings, "INFO", "todo_fixme", path, idx, "发现 TODO/FIXME", line)
        if stripped.startswith("print(") and "debug" in stripped.lower():
            add(findings, "INFO", "debug_print", path, idx, "疑似调试 print", line)


def scan_text(path: Path, findings: list[Finding]):
    if path.suffix.lower() == ".json":
        try:
            json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            add(findings, "ERROR", "json_parse", path, 0, f"JSON 解析失败：{exc}")
    try:
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
    except Exception:
        return
    for idx, line in enumerate(text.splitlines(), start=1):
        if re.match(r"^(<<<<<<<|=======\s*$|>>>>>>>)", line):
            add(findings, "ERROR", "merge_conflict", path, idx, "发现 Git 冲突标记", line)


def main(argv: list[str] | None = None) -> int:
    global ROOT, REPORT, JSON_REPORT

    parser = argparse.ArgumentParser(description="地毯式扫描指定项目源码")
    parser.add_argument("--root", type=Path, default=ROOT, help="项目根目录，默认当前仓库")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"ERROR=1 ROOT_NOT_FOUND={root}")
        return 2
    ROOT = root
    REPORT = ROOT / "code_fix_report" / "carpet_code_scan_report.md"
    JSON_REPORT = ROOT / "code_fix_report" / "carpet_code_scan_report.json"

    findings: list[Finding] = []
    code_files = list(iter_files(CODE_SUFFIXES))
    text_files = list(iter_files(TEXT_SUFFIXES))

    for path in code_files:
        scan_python(path, findings)
    for path in text_files:
        if path.suffix.lower() not in CODE_SUFFIXES:
            scan_text(path, findings)

    counts = Counter(f.severity for f in findings)
    by_category = Counter(f.category for f in findings)
    _write_reports(code_files, text_files, findings, counts, by_category)

    print(f"CODE_FILES={len(code_files)} TEXT_FILES={len(text_files)} ERROR={counts.get('ERROR',0)} WARN={counts.get('WARN',0)} INFO={counts.get('INFO',0)}")
    print(f"REPORT={REPORT}")
    if not code_files:
        print(f"FAIL: 未扫描到 Python/spec 源码，拒绝将空扫描记为通过；ROOT={ROOT}")
        return 2
    return 1 if counts.get("ERROR", 0) else 0


def _write_reports(
    code_files: list[Path], text_files: list[Path], findings: list[Finding],
    counts: Counter[str], by_category: Counter[str],
) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    JSON_REPORT.write_text(
        json.dumps({
            "code_files_scanned": len(code_files),
            "text_files_scanned": len(text_files),
            "counts": dict(counts),
            "categories": dict(by_category),
            "findings": [asdict(f) for f in findings],
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    lines = [
        "# 地毯式代码扫描报告",
        "",
        "## 扫描范围",
        "",
        f"- Python/spec 文件：{len(code_files)}",
        f"- 文本/JSON/Markdown 配置文件：{len(text_files)}",
        "- 已排除：`.venv`、`build`、`dist`、`novel_projects`、`task_tracking`、日志和缓存目录、`backup_files`（备份副本）、`.runtime`（解释器/依赖）。",
        "",
        "## 统计",
        "",
        f"- ERROR：{counts.get('ERROR', 0)}",
        f"- WARN：{counts.get('WARN', 0)}",
        f"- INFO：{counts.get('INFO', 0)}",
        "",
        "## 分类",
        "",
    ]
    for category, count in by_category.most_common():
        lines.append(f"- {category}: {count}")
    lines += ["", "## 详细问题", ""]
    if not findings:
        lines.append("未发现问题。")
    else:
        for f in sorted(findings, key=lambda x: ({"ERROR": 0, "WARN": 1, "INFO": 2}.get(x.severity, 9), x.file, x.line)):
            loc = f"`{f.file}`" + (f":{f.line}" if f.line else "")
            lines.append(f"- [{f.severity}] {f.category} {loc}：{f.message}")
            if f.snippet:
                lines.append(f"  - 片段：`{f.snippet}`")
    REPORT.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
