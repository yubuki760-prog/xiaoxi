"""Python 代码区域索引：用稳定限定名而非行号支持并行 claim。"""
from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CodeRegion:
    qualified_name: str
    kind: str
    parent: str
    start_line: int
    end_line: int
    content_sha256: str

    def to_dict(self) -> dict[str, object]:
        return {
            "qualified_name": self.qualified_name, "kind": self.kind,
            "parent": self.parent, "start_line": self.start_line,
            "end_line": self.end_line, "content_sha256": self.content_sha256,
        }


class RegionNotFoundError(ValueError):
    pass


RegionNotFound = RegionNotFoundError


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def parse_regions(source: str) -> dict[str, CodeRegion]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        location = f"line {exc.lineno}" if exc.lineno else "未知行"
        message = f"源码语法解析失败（{location}），无法安全划分代码区域: {exc.msg}"
        raise RegionNotFound(message) from exc
    lines = source.splitlines()
    regions: dict[str, CodeRegion] = {}

    def visit(body: list[ast.stmt], parent: str = "") -> None:
        for node in body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            name = f"{parent}.{node.name}" if parent else node.name
            segment = "\n".join(lines[node.lineno - 1:node.end_lineno or node.lineno])
            kind = "class" if isinstance(node, ast.ClassDef) else (
                "method" if parent else "function"
            )
            regions[name] = CodeRegion(
                qualified_name=name, kind=kind, parent=parent,
                start_line=node.lineno, end_line=node.end_lineno or node.lineno,
                content_sha256=_sha(segment),
            )
            if isinstance(node, ast.ClassDef):
                visit(node.body, name)

    visit(tree.body)
    return regions


def index_file(path: Path) -> dict[str, CodeRegion]:
    try:
        source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        message = f"源码读取失败，无法划分代码区域: {path}: {exc}"
        raise RegionNotFound(message) from exc
    return parse_regions(source)


def resolve_region(path: Path, symbol: str = "", line: int = 0) -> CodeRegion:
    regions = index_file(path)
    if symbol:
        normalized = symbol.strip().lstrip(".")
        if normalized in regions:
            return regions[normalized]
        matches = [item for name, item in regions.items() if name.endswith("." + normalized)]
        if len(matches) == 1:
            return matches[0]
        msg = f"区域不存在或限定名不唯一: {symbol}"
        raise RegionNotFound(msg)
    if line > 0:
        containing = [
            item for item in regions.values()
            if item.start_line <= line <= item.end_line
        ]
        if containing:
            return max(containing, key=lambda item: item.start_line)
    msg = "需要唯一 --symbol 或位于函数/类内的 --line"
    raise RegionNotFound(msg)


def region_overlaps(left: str, right: str) -> bool:
    """同一区域、父子区域重叠；module:* 与所有区域重叠。"""
    left = left.strip()
    right = right.strip()
    if not left or not right or left == "module:*" or right == "module:*":
        return True
    if left == right:
        return True
    return left.startswith(right + ".") or right.startswith(left + ".")
