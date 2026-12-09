"""网文技法知识库导入工具（批0 · 质量增强线）。

用途：把 `test_output/交接_网文写作方法论调研_20261203/知识库_网文技法条目.md` 的 45 条
技法条目，幂等导入 `knowledge_base/permanent_rules.db` 的 `writing_common_sense` 表，
供 `core/context_builder.py` 写作常识注入通道（_inject_writing_common_sense）检索注入。

契约（交接_质量增强执行交接 §2 批0）：
- 注入文案逐字整段落库（content 不截断、不改写、不硬化成命令）；
- 适用=「通配…」→ category「通用」（恒匹配 1.0）；题材限定保留原文（豁免经题材匹配度生效）；
- 等级 L1→'A'、L2→'B'（与 _wcs_load_rules 的 importance 排序契约一致）；
- 幂等：重复导入行数不变（topic 主键 + INSERT OR REPLACE）。

纯 stdlib（sqlite3/re/argparse/pathlib），零 LLM、确定性。
"""
from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MD = (
    PROJECT_ROOT
    / "test_output"
    / "交接_网文写作方法论调研_20261203"
    / "知识库_网文技法条目.md"
)
DEFAULT_DB = PROJECT_ROOT / "knowledge_base" / "permanent_rules.db"

_RE_TOPIC = re.compile(r"^###\s+(\[[^\]]+\]\s*.+?)\s*$")
_RE_CONTENT = re.compile(r"^-\s*\*\*条目内容\*\*：(.+)$")
_RE_INJECT = re.compile(r"^-\s*\*\*注入文案\*\*：(.+)$")
_RE_LEVEL = re.compile(
    r"^-\s*\*\*等级\*\*：\s*(L\d)\s*｜\s*\*\*适用\*\*：\s*(.+?)\s*｜\s*\*\*来源\*\*：\s*(.+?)\s*$"
)

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS writing_common_sense (
    topic TEXT PRIMARY KEY,
    category TEXT,
    importance TEXT,
    content TEXT
)
"""

_UPSERT = (
    "INSERT OR REPLACE INTO writing_common_sense "
    "(topic, category, importance, content) VALUES (?, ?, ?, ?)"
)


def map_category(raw: str) -> str:
    """适用原文 → 落库 category。通配（含括号注记）→「通用」恒匹配；题材限定保留原文。"""
    raw = (raw or "").strip()
    if raw.startswith("通配"):
        return "通用"
    return raw


def map_importance(level: str) -> str:
    """等级 L1/L2 → importance 'A'/'B'（S 预留给更高优先级，本库不产生）。"""
    level = (level or "").strip().upper()
    return {"L1": "A", "L2": "B"}.get(level, "B")


def parse_knowledge_base(md_path: str | Path) -> list[dict]:
    """解析知识库 md → 条目列表（topic/level/category/importance/content/source）。

    每条 = `### [XX-NN] 标题` + 3 条单行 bullet（条目内容/注入文案/等级行）。
    解析到条目但字段缺失时抛 ValueError（防静默丢字段落半截库）。
    """
    md_path = Path(md_path)
    entries: list[dict] = []
    current: dict | None = None
    for lineno, line in enumerate(md_path.read_text(encoding="utf-8").splitlines(), 1):
        m_topic = _RE_TOPIC.match(line)
        if m_topic:
            if current is not None:
                _validate_entry(current, md_path, lineno)
                entries.append(current)
            current = {"topic": m_topic.group(1), "content": "", "level": "", "适用": "", "source": ""}
            continue
        if current is None:
            continue
        m = _RE_CONTENT.match(line)
        if m:
            current["content"] = m.group(1).strip()
            continue
        m = _RE_INJECT.match(line)
        if m:
            current["content"] = m.group(1).strip()  # 注入文案优先，整段逐字
            current["_has_inject"] = True
            continue
        m = _RE_LEVEL.match(line)
        if m:
            current["level"] = m.group(1).strip()
            current["适用"] = m.group(2).strip()
            current["source"] = m.group(3).strip()
    if current is not None:
        _validate_entry(current, md_path, lineno)
        entries.append(current)

    return [
        {
            "topic": e["topic"],
            "level": e["level"],
            "category": map_category(e["适用"]),
            "importance": map_importance(e["level"]),
            "content": e["content"],
            "source": e["source"],
        }
        for e in entries
    ]


def _validate_entry(entry: dict, md_path: Path, lineno: int) -> None:
    missing = [k for k in ("content", "level") if not entry.get(k)]
    if missing:
        msg = f"{md_path} 第 {lineno} 行前条目 {entry.get('topic')!r} 缺字段: {missing}"
        raise ValueError(msg)
    if not entry.get("_has_inject"):
        msg = f"{md_path} 条目 {entry.get('topic')!r} 缺「注入文案」行（须整段注入文案）"
        raise ValueError(msg)


def import_entries(entries: list[dict], db_path: str | Path) -> int:
    """建表（IF NOT EXISTS）+ 幂等导入。返回导入条数。"""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path), timeout=10) as conn:
        conn.execute(_CREATE_TABLE)
        for e in entries:
            conn.execute(_UPSERT, (e["topic"], e["category"], e["importance"], e["content"]))
        conn.commit()
    return len(entries)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="导入网文技法条目到 writing_common_sense 知识表")
    ap.add_argument("--md", default=str(DEFAULT_MD), help="知识库 markdown 路径")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="目标 sqlite 库路径")
    args = ap.parse_args(argv)

    entries = parse_knowledge_base(args.md)
    n = import_entries(entries, args.db)
    l1 = sum(1 for e in entries if e["level"] == "L1")
    l2 = sum(1 for e in entries if e["level"] == "L2")
    print(f"IMPORT-OK {n} 条（L1={l1} L2={l2}）→ {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
