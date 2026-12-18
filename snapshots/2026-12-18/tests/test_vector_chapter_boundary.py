"""向量正文检索的章节上界与 LoreRetriever 接线。"""
from __future__ import annotations

from core.lore_retriever import LoreRetriever


class FakeVector:
    def __init__(self):
        self.calls = []

    def search_content(self, query, **kwargs):
        self.calls.append(kwargs)
        return []


def test_lore_retriever_passes_before_chapter_only_when_known(tmp_path):
    vector = FakeVector()
    retriever = LoreRetriever(str(tmp_path), vector_memory=vector, cache_enabled=False)

    retriever.retrieve_relevant_lore("林默调查铜钥匙", chapter_num=4)
    retriever.retrieve_relevant_lore("其他作品大纲")

    assert vector.calls[0]["before_chapter"] == 4
    assert "before_chapter" not in vector.calls[1]


def test_lore_retriever_accepts_task_plan_chapter(tmp_path):
    vector = FakeVector()
    retriever = LoreRetriever(str(tmp_path), vector_memory=vector, cache_enabled=False)

    retriever.retrieve_relevant_lore({"chapter_num": 7, "title": "第七章"})

    assert vector.calls[0]["before_chapter"] == 7


def test_vector_search_filters_future_accepted_records(tmp_path, monkeypatch):
    import json

    from core import config
    from core.vector_memory import VectorMemory

    root = tmp_path / "vector"
    root.mkdir()
    for chapter in (2, 5):
        record = {
            "content_id": f"chapter_{chapter:04d}",
            "content_preview": f"第{chapter}章正文关键词铜钥匙",
            "keywords": ["铜钥匙"], "character_mentions": ["林默"],
            "metadata": {"chapter": chapter},
        }
        (root / f"chapter_{chapter:04d}.json").write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(config, "is_artifact_enabled", lambda *a, **k: True)
    monkeypatch.setenv("XIAOXI_DISABLE_LLM_RERANK", "1")
    monkeypatch.setattr("core.vector_accepted_visibility.record_is_accepted", lambda *a: True)
    memory = VectorMemory(project_dir=str(tmp_path))
    memory.vector_dir = str(root)
    monkeypatch.setattr(memory, "_semantic_rerank_results", lambda _query, rows, _limit: rows)

    results = memory.search_content("铜钥匙 林默", before_chapter=4)

    assert [row["chapter"] for row in results] == [2]
    assert memory.search_content("铜钥匙 林默")
