"""P380: 自我进化网络学习与效果分析对坏输入安全。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from core.self_evolution_engine import SelfEvolutionEngine


def _engine(tmp_path: Path) -> SelfEvolutionEngine:
    engine = SelfEvolutionEngine.__new__(SelfEvolutionEngine)
    engine.learning_dir = tmp_path / "learning"
    engine.learning_dir.mkdir()
    engine._project_root = tmp_path
    engine.log_callback = None
    engine._meta_engine = None
    engine._quality_guardian = None
    engine._strategy_db = None
    engine._cross_platform_bridge = None
    return engine


def test_extract_json_and_capability_gap_bad_llm(tmp_path: Path, monkeypatch: Any) -> None:
    engine = _engine(tmp_path)
    assert engine._extract_json(None) == {}
    assert engine._extract_json("[]") == {}
    monkeypatch.setattr("core.self_evolution_engine.call_ollama_safe", lambda *a, **k: None)
    monkeypatch.setattr(
        "core.native_engine_self_builder.NativeEngineSelfBuilder.analyze_gap_without_llm",
        lambda *a, **k: {"need_learning": False},
    )
    assert engine.analyze_capability_gap(None)["need_learning"] is False


def test_learn_from_web_bad_gap_and_results(tmp_path: Path, monkeypatch: Any) -> None:
    engine = _engine(tmp_path)
    monkeypatch.setattr("core.self_evolution_engine.call_ollama_safe", lambda *a, **k: {"content": "[]"})
    assert engine.learn_from_web(None)["gap"] == {}

    monkeypatch.setattr(engine, "search_domestic_web", lambda *a, **k: [None, "bad", {"url": "https://example.com"}])
    monkeypatch.setattr(engine, "fetch_page_text", lambda url: "内容" * 100)
    record = engine.learn_from_web(
        {"search_queries": [None, "q"]},
        max_pages="bad",
    )
    assert isinstance(record["pages"], list)
    assert len(record["pages"]) == 1


def test_effectiveness_non_mapping_report_and_bad_evaluation(tmp_path: Path, monkeypatch: Any) -> None:
    engine = _engine(tmp_path)
    result = engine.analyze_evolution_effectiveness(None)
    assert result["quality_verdict"] == "unknown"
    assert result["recommended_strategy"] == "default"

    class _Guardian:
        def get_latest_snapshot(self) -> dict[str, Any]:
            return {"before": 1}

        def evaluate_evolution(self, before: Any, report: Any) -> dict[str, Any]:
            return {"verdict": "improved", "overall_improvement": "bad"}

        def take_snapshot(self, report: Any) -> None:
            return None

    monkeypatch.setattr(engine, "_quality_guardian", _Guardian())
    result = engine.analyze_evolution_effectiveness({})
    assert result["quality_verdict"] == "improved"
    assert isinstance(result["insights"], list)


def test_audit_non_mapping_entry_is_ignored(tmp_path: Path) -> None:
    engine = _engine(tmp_path)
    engine.audit_file = tmp_path / "audit.json"
    engine._append_audit(None)
    assert json_events(engine.audit_file) == []


def json_events(path: Path) -> list[Any]:
    import json

    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["events"]
