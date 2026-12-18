"""P302: corrupted personality containers must not poison prompts or learning counters."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import core.personality as personality_mod
from core.personality import PersonalityManager


@pytest.fixture
def manager(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> PersonalityManager:
    monkeypatch.setattr(personality_mod, "KNOWLEDGE_BASE_DIR", str(tmp_path))
    instance = PersonalityManager(log_callback=lambda *_a, **_k: None)
    raw: dict[str, Any] = {
        "base": None,
        "user_preferences": {"favorite_topics": None, "disliked_topics": [None, {"x": 1}, "bad"]},
        "memory": {"user_name": None, "user_habits": None, "past_corrections": 7},
        "learning": {
            "total_conversations": "bad",
            "total_tasks": None,
            "success_count": None,
            "success_rate": float("nan"),
        },
        "backdoor": None,
    }
    Path(instance.personality_file).write_text(json.dumps(raw), encoding="utf-8")
    instance.load_personality()
    return instance


def test_load_normalizes_bad_sections(manager: PersonalityManager) -> None:
    personality = manager.personality
    assert isinstance(personality["base"], dict)
    assert personality["base"]["name"] == "筱溪"
    assert personality["user_preferences"]["favorite_topics"] == []
    assert personality["user_preferences"]["disliked_topics"] == ["bad"]
    assert personality["memory"]["user_habits"] == []
    assert personality["memory"]["past_corrections"] == []
    assert personality["learning"]["total_conversations"] == 0
    assert personality["learning"]["success_rate"] == 0.0

    context = manager.get_context()
    assert "名字：筱溪" in context
    assert "0.0%" in context
    stats = manager.get_stats()
    assert stats["conversations"] == 0
    assert stats["success_rate"] == 0.0


def test_increment_recovers_from_bad_counters(manager: PersonalityManager) -> None:
    manager.save_personality = lambda: None  # type: ignore[method-assign]

    manager.increment_conversation()
    manager.increment_task(success=True)

    learning = manager.personality["learning"]
    assert learning["total_conversations"] == 1
    assert learning["total_tasks"] == 1
    assert learning["success_count"] == 1
    assert learning["success_rate"] == 1.0


def test_add_memory_recovers_non_list_bucket(manager: PersonalityManager) -> None:
    manager.save_personality = lambda: None  # type: ignore[method-assign]
    manager.personality["memory"]["past_corrections"] = None

    manager.add_memory("past_corrections", {"original": "a", "corrected": "b"})

    rows = manager.personality["memory"]["past_corrections"]
    assert len(rows) == 1
    assert rows[0]["content"] == {"original": "a", "corrected": "b"}
