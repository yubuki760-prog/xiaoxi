"""P375: 空闲学习状态、知识需求队列与历史记录对坏数据安全。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from core.idle_learning_engine import IdleLearningEngine

ERR_GOAL = "goal failed"


def _engine(tmp_path: Path) -> IdleLearningEngine:
    return IdleLearningEngine(tmp_path, idle_threshold_seconds=0, min_interval_minutes=0)


def test_state_and_goals_normalize_non_list_and_bad_timestamp(tmp_path: Path) -> None:
    engine = _engine(tmp_path)
    engine.state_path.write_text(json.dumps({"next_goals": None, "last_run_at": "bad"}), encoding="utf-8")
    state = engine.load_state()
    goals = engine._next_goals(state)
    assert goals[: len(engine.DEFAULT_GOALS)] == engine.DEFAULT_GOALS
    assert engine._parse_dt(None) is None
    assert engine._parse_dt("2026-12-17T00:00:00") is not None

    engine.state_path.write_text("[]", encoding="utf-8")
    assert engine.load_state()["next_goals"] == engine.DEFAULT_GOALS


def test_recent_results_skip_bad_json_and_non_object_entries(tmp_path: Path) -> None:
    engine = _engine(tmp_path)
    engine.history_path.write_text(
        "\n".join([
            "{bad",
            "[]",
            json.dumps({"goal": "g", "outcome": "learned"}),
            json.dumps({"goal": "g", "outcome": "error"}),
        ]),
        encoding="utf-8",
    )
    assert engine._get_goal_recent_results("g", n=None) == ["error", "learned"]
    assert engine._get_goal_recent_results(None, n=2) == []


def test_rotate_goals_bad_completed_and_goals(tmp_path: Path) -> None:
    engine = _engine(tmp_path)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(engine, "_get_goal_recent_results", lambda goal, n=5: [])
    goals = ["a", "b"]
    assert engine._rotate_goals(goals, None) == ["a", "b"]
    assert engine._rotate_goals(None, ["a"]) == []
    assert engine._rotate_goals(goals, ["a", "b"]) == goals


def test_unmet_needs_skips_bad_entries_and_retry_counts(tmp_path: Path, monkeypatch: Any) -> None:
    engine = _engine(tmp_path)
    need_path = tmp_path / "knowledge_base" / "unmet_knowledge_needs.json"
    need_path.parent.mkdir(parents=True)
    rows: list[Any] = [
        None,
        "bad",
        {"query": None},
        {"query": "q1", "retry_count": "bad"},
        {"query": "q2", "retry_count": 2},
    ]
    need_path.write_text(json.dumps(rows), encoding="utf-8")

    class _SLE:
        def __init__(self, log_callback: Any = None) -> None:
            pass

        def identify_knowledge_gap(self, query: str) -> dict[str, Any]:
            return {"query": query}

        def find_learning_resources(self, gap: Any) -> list[Any]:
            return []

        def select_learning_method(self, gap: Any, resources: Any) -> str:
            return "method"

        def execute_learning(self, gap: Any, method: Any, resources: Any) -> dict[str, Any]:
            return {"success": False}

    monkeypatch.setattr("core.self_learning_engine.SelfLearningEngine", _SLE)
    result = engine._resolve_unmet_needs()
    assert result["outcome"] == "attempted"
    remaining = json.loads(need_path.read_text(encoding="utf-8"))
    assert [row.get("query") for row in remaining if isinstance(row, dict)] == ["q1"]
    assert remaining[0]["retry_count"] == 1


def test_unmet_needs_corrupt_json_returns_failed(tmp_path: Path) -> None:
    engine = _engine(tmp_path)
    need_path = tmp_path / "knowledge_base" / "unmet_knowledge_needs.json"
    need_path.parent.mkdir(parents=True)
    need_path.write_text("{bad", encoding="utf-8")
    assert engine._resolve_unmet_needs()["outcome"] == "failed"


def test_run_cycle_isolates_goal_failure_and_bad_max_tasks(tmp_path: Path) -> None:
    engine = _engine(tmp_path)
    calls: list[str] = []

    def execute(goal: str) -> dict[str, Any]:
        calls.append(goal)
        raise RuntimeError(ERR_GOAL)

    pytest.MonkeyPatch().setattr(engine, "_execute_goal", execute)
    report = engine.run_idle_cycle(force=True, max_tasks="bad")
    assert report["success"] is True
    assert report["results"][-1]["goal"] == "fallback_goal_creation"
    assert report["next_goals"]
    assert engine.latest_report_path.exists()
