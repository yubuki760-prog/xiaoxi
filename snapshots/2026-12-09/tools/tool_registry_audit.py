#!/usr/bin/env python3
"""只读审计 tools/ 顶层脚本的文档登记、失效路径与硬编码数量。

退出码：0 通过；1 存在登记/路径/数量问题；2 参数或 root 无效。
仅使用标准库，不执行被审计工具，也不写入任何文件。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

DOCUMENTS = ("AGENTS.md", "docs/索引_工具与闸门.md")
EXCLUDED_DIRS = {"backup", "test_output", ".runtime"}
COUNT_RE = re.compile(r"(\d+)\s*个顶层脚本")
PATH_RE = re.compile(
    r"(?<![<])tools/[^\s<>(){}\[\]`'\"，。；：、|]+?\.py(?![A-Za-z0-9_>])"
)
NAME_CHARS = r"A-Za-z0-9_"


class AuditError(Exception):
    """root 不完整或输入不可读，属于用法/环境错误（exit 2）。"""


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        msg = f"无法读取 {path}: {exc}"
        raise AuditError(msg) from exc


def _resolve_root(value: str | os.PathLike[str]) -> Path:
    try:
        root = Path(value).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        msg = f"root 不存在或不可访问: {value}"
        raise AuditError(msg) from exc
    if not root.is_dir():
        msg = f"root 不是目录: {root}"
        raise AuditError(msg)
    if not (root / "tools").is_dir():
        msg = f"root 缺少 tools/ 目录: {root}"
        raise AuditError(msg)
    for rel in DOCUMENTS:
        if not (root / rel).is_file():
            msg = f"root 缺少必需文档: {rel}"
            raise AuditError(msg)
    return root


def _top_level_tools(root: Path) -> list[str]:
    try:
        return sorted(
            entry.name
            for entry in (root / "tools").iterdir()
            if entry.is_file() and entry.suffix == ".py" and entry.name != "__init__.py"
        )
    except OSError as exc:
        msg = f"无法扫描 tools/: {exc}"
        raise AuditError(msg) from exc


def _mentioned_names(text: str, names: list[str]) -> set[str]:
    """按完整文件名匹配，避免 alpha.py 误命中 longer_alpha.py。"""
    return {
        name
        for name in names
        if re.search(
            rf"(?<![{NAME_CHARS}]){re.escape(name)}(?![{NAME_CHARS}])", text
        )
    }


def _gate_mentions(root: Path, names: list[str]) -> set[str]:
    gate = root / "tools" / "run_regression_gate.py"
    if not gate.is_file():
        return set()
    return _mentioned_names(_read_text(gate), names)


def _pytest_mentions(root: Path, names: list[str]) -> set[str]:
    """只读遍历 tests/*.py，并在遍历前剪枝排除目录。"""
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return set()
    mentioned: set[str] = set()
    try:
        for dirpath, dirnames, filenames in os.walk(tests_dir):
            dirnames[:] = sorted(
                name
                for name in dirnames
                if name not in EXCLUDED_DIRS and name != "__pycache__"
            )
            for filename in filenames:
                if not filename.endswith(".py"):
                    continue
                text = _read_text(Path(dirpath) / filename)
                mentioned.update(_mentioned_names(text, names))
    except OSError as exc:
        msg = f"无法扫描 tests/: {exc}"
        raise AuditError(msg) from exc
    return mentioned


def _inside_root(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve(strict=False).relative_to(root)
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def _documented_path_state(root: Path, rel: str) -> str:
    """返回 exists / missing / ignored；无匹配的通配符与占位不报错。"""
    if ".." in Path(rel).parts:
        return "missing"
    has_glob = glob.has_magic(rel)
    if has_glob:
        try:
            matches = list(root.glob(rel))
        except (OSError, ValueError, NotImplementedError):
            return "ignored"
        if not matches:
            return "ignored"
        return "exists" if any(item.is_file() for item in matches) else "missing"
    candidate = root / rel
    if not _inside_root(root, candidate):
        return "missing"
    return "exists" if candidate.is_file() else "missing"


def _document_issues(
    root: Path, documents: dict[str, str], actual_count: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    broken: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    seen_paths: set[tuple[str, int, str]] = set()

    for rel, text in documents.items():
        for line_number, line in enumerate(text.splitlines(), start=1):
            if rel == "AGENTS.md":
                for match in COUNT_RE.finditer(line):
                    documented = int(match.group(1))
                    if documented != actual_count:
                        mismatches.append(
                            {
                                "document": rel,
                                "line": line_number,
                                "documented": documented,
                                "actual": actual_count,
                            }
                        )
            for match in PATH_RE.finditer(line):
                path = match.group(0).rstrip(".,;")
                key = (rel, line_number, path)
                if key in seen_paths:
                    continue
                seen_paths.add(key)
                state = _documented_path_state(root, path)
                if state == "missing":
                    broken.append(
                        {"document": rel, "line": line_number, "path": path}
                    )

    broken.sort(key=lambda item: (item["document"], item["line"], item["path"]))
    return broken, mismatches


def audit(root_value: str | os.PathLike[str]) -> dict[str, Any]:
    """执行一次只读审计并返回可 JSON 序列化的报告。"""
    root = _resolve_root(root_value)
    names = _top_level_tools(root)
    documents = {rel: _read_text(root / rel) for rel in DOCUMENTS}
    doc_text = "\n".join(documents.values())
    registered = _mentioned_names(doc_text, names)
    in_gate = _gate_mentions(root, names)
    in_tests = _pytest_mentions(root, names)

    tools: list[dict[str, Any]] = []
    for name in names:
        if name not in registered:
            classification = "unregistered"
        elif name in in_gate:
            classification = "gate"
        elif name in in_tests:
            classification = "pytest"
        else:
            classification = "manual"
        tools.append(
            {
                "name": name,
                "classification": classification,
                "registered": name in registered,
                "in_gate": name in in_gate,
                "in_tests": name in in_tests,
            }
        )

    broken, mismatches = _document_issues(root, documents, len(names))
    unregistered = sorted(set(names) - registered)
    counts = {
        category: sum(item["classification"] == category for item in tools)
        for category in ("gate", "pytest", "manual", "unregistered")
    }
    ok = not (unregistered or broken or mismatches)
    return {
        "root": str(root),
        "ok": ok,
        "tools": tools,
        "unregistered_tools": unregistered,
        "broken_doc_paths": broken,
        "count_mismatches": mismatches,
        "summary": {
            "tools": len(names),
            **counts,
            "broken_doc_paths": len(broken),
            "count_mismatches": len(mismatches),
        },
    }


def _print_text(report: dict[str, Any]) -> None:
    summary = report["summary"]
    result = "PASS" if report["ok"] else "FAIL"
    print(
        f"工具登记审计: {result} | tools={summary['tools']} "
        f"gate={summary['gate']} pytest={summary['pytest']} "
        f"manual={summary['manual']} unregistered={summary['unregistered']} "
        f"broken_paths={summary['broken_doc_paths']} "
        f"count_mismatches={summary['count_mismatches']}"
    )
    for item in report["tools"]:
        print(f"[{item['classification']}] {item['name']}")
    for name in report["unregistered_tools"]:
        print(f"UNREGISTERED {name}")
    for item in report["broken_doc_paths"]:
        print(f"BROKEN_PATH {item['document']}:{item['line']} {item['path']}")
    for item in report["count_mismatches"]:
        print(
            f"COUNT_MISMATCH {item['document']}:{item['line']} "
            f"documented={item['documented']} actual={item['actual']}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="项目根目录（默认：本工具所在仓库根目录）",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="输出 JSON 报告")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = audit(args.root)
    except AuditError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
