#!/usr/bin/env python3
"""规则/文档「索引先行 · 按节取读」检索工具（纯标准库 · 确定性）。

强约束（AGENTS.md 索引先行通则）：读任何规则/规格/交接/断点/对接文件前，
先用本工具拿到「文件 → 节 → 行」定位，再 Read ±20 行定点取读，禁止整读大文件。

用法：
    python tools/rule_lookup.py outline AGENTS.md           # 打印文件标题大纲（行号+标题）
    python tools/rule_lookup.py find 索引 备份              # 多词 AND 命中，返回 文件:行 [节] 片段
    python tools/rule_lookup.py find 断点 --in docs         # 限定目录/通配符语料
    python tools/rule_lookup.py corpus                      # 列出默认可检索的规则/文档语料

退出码：0 有命中/成功；1 无命中；2 用法或文件错误。
"""
from __future__ import annotations

import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 默认语料：根目录规则文件 + docs/ 下索引与规则文件（均为 md）。
DEFAULT_CORPUS = [
    "AGENTS.md", "工作规则_踩坑纪律汇总.md", "反编造取证细则.md",
    "ARCHITECTURE_ENGINE_RULES.md", "项目快照介绍_快速上手.md",
    "docs/规则_会话协调与防漂移.md",
    "docs/索引_规则与文档.md", "docs/索引_接口清单.md", "docs/索引_模块目录.md",
    "docs/索引_工具与闸门.md", "docs/统一接口索引_先读我.md", "docs/巨型文件拆解说明.md",
]

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def _iter_lines(path: Path):
    """逐行产出 (行号, 行文本, 所属节标题, 是否围栏内)。

    跳过 ``` / ~~~ 代码围栏内的 # 注释，避免被误判为标题。
    """
    in_fence = False
    section = "(文件头)"
    for i, line in enumerate(
        path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1
    ):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            yield i, line, section, in_fence
            continue
        if not in_fence:
            m = HEADING_RE.match(line)
            if m:
                section = m.group(2).strip()
        yield i, line, section, in_fence


def _reconfigure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")


def _resolve_corpus(pattern: str | None) -> list[Path]:
    """返回可读的 md 语料文件列表；pattern 为子串或 glob 时过滤。"""
    files: list[Path] = []
    for rel in DEFAULT_CORPUS:
        p = ROOT / rel
        if p.is_file():
            files.append(p)
    if not pattern:
        return files
    if any(ch in pattern for ch in "*?["):
        files = [p for p in files if p.match(pattern) or p.name == pattern]
    else:
        low = pattern.lower()
        files = [p for p in files if low in str(p).lower()]
    return files


def _outline(path: Path) -> int:
    if not path.is_file():
        print(f"FAIL 文件不存在: {path}")
        return 2
    print(f"== {path.relative_to(ROOT)} ==")
    count = 0
    for i, line, _sec, in_fence in _iter_lines(path):
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if m:
            level = len(m.group(1))
            print(f"L{i:<5} {'  ' * (level - 1)}{m.group(2).strip()}")
            count += 1
    if count == 0:
        print("(无标题行；用 find 关键词定位)")
    return 0


def _find(pattern: str | None, kws: list[str]) -> int:
    files = _resolve_corpus(pattern)
    if not files:
        print(f"FAIL 语料为空（pattern={pattern}）")
        return 2
    total = 0
    for path in files:
        rel = path.relative_to(ROOT)
        hits: list[tuple[int, str, str]] = []
        for i, line, section, _in_fence in _iter_lines(path):
            low = line.lower()
            if all(k in low for k in kws):
                hits.append((i, section, line.strip()))
        if hits:
            print(f"== {rel} ==")
            for i, sec, text in hits:
                print(f"L{i:<5} [{sec}] {text[:100]}")
            total += len(hits)
    if total == 0:
        print(f"NO-HIT 关键词={kws}；换同义词/中文关键词，或 rg 扩到 docs/ 全搜")
        return 1
    print(f"HITS {total}")
    return 0


def _corpus() -> int:
    files = _resolve_corpus(None)
    for p in files:
        print(p.relative_to(ROOT))
    print(f"TOTAL {len(files)} 语料文件")
    return 0 if files else 1


def main(argv: list[str]) -> int:
    _reconfigure_stdout()
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "outline":
        rc = 0
        if not rest:
            print("用法: rule_lookup.py outline <文件...>")
            return 2
        for f in rest:
            rc = max(rc, _outline(Path(f) if Path(f).is_absolute() else ROOT / f))
        return rc
    if cmd == "corpus":
        return _corpus()
    if cmd == "find":
        pattern = None
        if "--in" in rest:
            idx = rest.index("--in")
            if idx + 1 >= len(rest):
                print("用法: --in <目录/通配符>")
                return 2
            pattern = rest[idx + 1]
            rest = rest[:idx] + rest[idx + 2:]
        kws = [k.lower() for k in rest if not k.startswith("-")]
        if not kws:
            print("用法: rule_lookup.py find <关键词...> [--in <pattern>]")
            return 2
        return _find(pattern, kws)
    print(f"FAIL 未知子命令: {cmd}（用 outline/find/corpus）")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
