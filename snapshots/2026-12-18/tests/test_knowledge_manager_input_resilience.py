"""P379: 知识管理文本、置信度、检索参数与导入对坏输入安全。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from core.knowledge_manager import KnowledgeManager


def _manager() -> KnowledgeManager:
    return KnowledgeManager.__new__(KnowledgeManager)


def test_similarity_and_initial_confidence_bad_inputs() -> None:
    manager = _manager()
    assert manager._content_similarity(None, "内容") == 0.0
    assert manager._content_similarity(["甲"], {"乙"}) == 0.0
    confidence = manager._calculate_initial_confidence(None, None)
    assert confidence == 0.5
    assert manager._calculate_initial_confidence("unknown", object()) == 0.5


def test_keyword_split_and_search_bad_inputs() -> None:
    manager = _manager()
    assert manager._split_keywords(None) == []
    assert manager._split_keywords(123) == []
    assert manager._split_keywords("小说") == ["小说"]
    assert manager.search_knowledge(None) == []
    assert manager.search_knowledge("   ") == []


def test_add_knowledge_rejects_empty_or_bad_content_before_db(monkeypatch: Any) -> None:
    manager = _manager()
    assert manager.add_knowledge(None, "内容")["success"] is False
    assert manager.add_knowledge("主题", None)["success"] is False
    assert manager.add_knowledge("主题", [])["success"] is False


def test_add_knowledge_valid_row_still_writes(monkeypatch: Any) -> None:
    import contextlib

    import core.knowledge_manager as module

    class _Cursor:
        def execute(self, *args: Any) -> None:
            return None

        def fetchall(self) -> list[Any]:
            return []

        def fetchone(self) -> tuple[int]:
            return (0,)

    class _Conn:
        def cursor(self) -> _Cursor:
            return _Cursor()

        def commit(self) -> None:
            return None

    manager = _manager()
    manager.db_path = ":memory:"
    manager.log_callback = None
    monkeypatch.setattr(module, "get_db_write_lock", lambda path: contextlib.nullcontext())
    monkeypatch.setattr(module, "get_db_connection", lambda *args, **kwargs: _Conn())
    result = manager.add_knowledge("写作技法", "具体而自然的场景描写", tags=["场景"])
    assert result["success"] is True
    assert result["version"] == 1


def test_import_knowledge_skips_bad_rows_and_non_list_root(tmp_path: Path) -> None:
    manager = _manager()
    calls: list[dict[str, Any]] = []

    def add_knowledge(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return {"success": True}

    cast(Any, manager).add_knowledge = add_knowledge
    source = tmp_path / "knowledge.json"
    source.write_text(json.dumps([None, "bad", {"topic": "甲", "content": "有效"}]), encoding="utf-8")
    result = manager.import_knowledge(str(source))
    assert result["success"] is True
    assert result["count"] == 1
    assert calls[0]["tags"] is None

    source.write_text(json.dumps({"topic": "not-list"}), encoding="utf-8")
    result = manager.import_knowledge(str(source))
    assert result["success"] is False


def test_safe_json_loads_bad_inputs() -> None:
    assert KnowledgeManager._safe_json_loads(None) == []
    assert KnowledgeManager._safe_json_loads("{bad") == []
    assert KnowledgeManager._safe_json_loads('{"a": 1}') == []
    assert KnowledgeManager._safe_json_loads('["x"]') == ["x"]
