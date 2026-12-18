"""Research facts must stay inside the selected project and not leak by task_id."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.research_knowledge_bridge import ResearchKnowledgeStore


@pytest.fixture
def store(tmp_path: Path, monkeypatch) -> ResearchKnowledgeStore:
    monkeypatch.setattr("core.research_knowledge_bridge.RESEARCH_KNOWLEDGE_DIR", tmp_path / "research")
    instance = ResearchKnowledgeStore()
    instance._memory_cache.clear()
    return instance


def _packets(topic: str) -> dict:
    return {topic: {"summary": f"事实-{topic}", "applicable_genres": ["历史"]}}


def test_same_task_id_in_different_projects_does_not_share_memory(store) -> None:
    first = {"task_id": "same-task", "project_id": "project-a"}
    second = {"task_id": "same-task", "project_id": "project-b"}
    assert store.save_knowledge(first, _packets("A"))
    assert store.save_knowledge(second, _packets("B"))

    assert "A" in store.load_knowledge(first)
    assert "B" in store.load_knowledge(second)

    assert store.clear_knowledge(first) == 1
    assert "A" not in store.load_knowledge(first)
    assert "B" in store.load_knowledge(second)


def test_path_like_project_id_cannot_escape_research_root(store, tmp_path: Path) -> None:
    plan = {"task_id": "t1", "project_id": "../../outside"}

    with pytest.raises(ValueError, match="project_id"):
        store.save_knowledge(plan, _packets("越界"))

    assert not (tmp_path / "outside").exists()


def test_malformed_record_is_skipped_and_valid_newest_record_used(store, tmp_path: Path) -> None:
    plan = {"task_id": "t1", "project_id": "p1"}
    project_dir = Path(store._get_project_dir(plan))
    (project_dir / "research_bad.json").write_text("{broken", encoding="utf-8")
    assert store.save_knowledge(plan, _packets("有效"))
    store._memory_cache.clear()

    loaded = store.load_knowledge(plan)

    assert "有效" in loaded


def test_non_mapping_record_is_not_returned_as_knowledge(store, tmp_path: Path) -> None:
    plan = {"task_id": "t1", "project_id": "p1"}
    project_dir = Path(store._get_project_dir(plan))
    (project_dir / "research_bad.json").write_text(json.dumps(["not", "a", "record"]), encoding="utf-8")

    assert store.load_knowledge(plan) == {}
