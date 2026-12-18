"""P370: 向量记忆写入/搜索对坏正文、章节、ID 与坏索引记录安全。"""
from __future__ import annotations

import json

from core import vector_memory as vm_module
from core.vector_memory import VectorMemory


def _memory(tmp_path, monkeypatch):
    monkeypatch.setattr(vm_module.config, "is_artifact_enabled", lambda *args, **kwargs: True)
    return VectorMemory(project_dir=str(tmp_path))


def test_store_bad_content_and_metadata_returns_failure(tmp_path, monkeypatch):
    memory = _memory(tmp_path, monkeypatch)
    for content in (None, 7, ["正文"]):
        result = memory.store_content("c1", content)
        assert result["success"] is False
        assert result["reason"] == "invalid_content"
    for content_id in (None, "", "../escape", "a/b", "a\\b", "a\x00b", "."):
        result = memory.store_content(content_id, "正文")
        assert result["success"] is False
        assert result["reason"] == "invalid_content_id"


def test_store_bad_chapter_normalized_and_valid(tmp_path, monkeypatch):
    memory = _memory(tmp_path, monkeypatch)
    for chapter in (None, "bad", -4):
        result = memory.store_content(f"c_{chapter}", "一段正文", {"chapter": chapter})
        assert result["success"] is True
    result = memory.store_content("chapter_0001", "他推门进入房间，雨声不断。", {"chapter": "1"})
    assert result["success"] is True
    assert result["filepath"].startswith(memory.vector_dir)


def test_search_bad_query_limit_and_corrupt_records(tmp_path, monkeypatch):
    memory = _memory(tmp_path, monkeypatch)
    assert memory.search_content(None) == []
    assert memory.search_content("") == []
    root = tmp_path / "system" / "vector_db" / "chapter_00"
    root.mkdir(parents=True)
    (root / "bad.json").write_text("[]", encoding="utf-8")
    (root / "partial.json").write_text(json.dumps({"content_id": "x"}), encoding="utf-8")
    (root / "good.json").write_text(json.dumps({
        "content_id": "good", "content_preview": "他推门进入房间",
        "keywords": ["推门"], "character_mentions": [],
        "metadata": {"chapter": 1},
    }), encoding="utf-8")
    rows = memory.search_content("推门", limit=None, before_chapter="bad")
    assert isinstance(rows, list)
    assert all(row.get("content_id") for row in rows)


def test_content_path_never_escapes(tmp_path, monkeypatch):
    memory = _memory(tmp_path, monkeypatch)
    path = memory._content_path("../escape", 1)
    assert path is None
    assert not (tmp_path / "escape.json").exists()
