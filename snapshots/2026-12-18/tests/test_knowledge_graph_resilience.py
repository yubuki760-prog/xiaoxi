"""知识注入与知识图谱旧库/脏数据回归。"""
from __future__ import annotations

import sqlite3

from core.knowledge_utilization_system import KnowledgeGraph, KnowledgeUtilizationSystem


def _source_db(path, *, tags_sql="tags TEXT", confidence="0.8"):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE knowledge (id TEXT PRIMARY KEY, topic TEXT, content TEXT, "
        f"confidence REAL, source TEXT{', ' + tags_sql if tags_sql else ''})"
    )
    conn.execute(
        "INSERT INTO knowledge VALUES (?, ?, ?, ?, ?"
        + (", ?" if tags_sql else "")
        + ")",
        ("k1", "伏笔", "线索需要回收", confidence, "test", "伏笔,结构")
        if tags_sql
        else ("k1", "伏笔", "线索需要回收", confidence, "test"),
    )
    conn.commit()
    conn.close()


def test_sync_without_legacy_tags_column_still_imports_nodes(tmp_path):
    source = tmp_path / "knowledge_base.db"
    _source_db(source, tags_sql="")
    graph = KnowledgeGraph(str(tmp_path / "knowledge_graph.db"))

    assert graph.sync_from_knowledge_manager(str(source)) == 1
    assert [node.id for node in graph.search_nodes("伏笔")] == ["k1"]


def test_sync_bad_confidence_does_not_abort_valid_rows(tmp_path):
    source = tmp_path / "knowledge_base.db"
    _source_db(source, confidence="not-a-number")
    graph = KnowledgeGraph(str(tmp_path / "knowledge_graph.db"))

    assert graph.sync_from_knowledge_manager(str(source)) == 1
    assert graph.search_nodes("伏笔")[0].confidence == 0.5


def test_requirement_list_skips_blank_and_none_values():
    context = KnowledgeUtilizationSystem().build_injection_context(
        requirements={"style": ["简洁", None, "  ", "克制"]}
    )

    assert "要求-style：简洁、克制" in context
    assert "None" not in context
