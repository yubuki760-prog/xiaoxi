"""首次学习流程对结构化 detail 与非 dict LLM 响应保持健壮。"""

from __future__ import annotations

from core.self_learning_engine import SelfLearningEngine


def _engine(monkeypatch, sub_result, llm_response):
    engine = object.__new__(SelfLearningEngine)
    engine._log = lambda *args, **kwargs: None
    engine.learning_logs = []
    monkeypatch.setattr(engine, "is_first_run_completed", lambda: False)
    monkeypatch.setattr(engine, "get_initial_learning_goals", lambda: [{"id": "g1", "type": "basic_capabilities"}])
    monkeypatch.setattr(engine, "_learn_basic_capabilities", lambda: sub_result)
    monkeypatch.setattr(engine, "mark_first_run_done", lambda: None)
    monkeypatch.setattr(engine, "_save_learning_log", lambda data: None)
    monkeypatch.setattr("core.config.ENABLE_SELF_LEARNING_LLM", True, raising=False)
    monkeypatch.setattr("core.config.call_ollama_safe", lambda *a, **k: llm_response, raising=False)
    import core.self_learning_engine as module
    monkeypatch.setattr(module, "call_ollama_safe", lambda *a, **k: llm_response, raising=False)
    return engine


def test_structured_detail_is_stringified(monkeypatch):
    engine = _engine(monkeypatch, {"success": True, "detail": {"count": 3}}, {"success": False})

    result = engine.perform_initial_learning(time_budget_minutes=10)

    assert result["goals_completed"] == 1


def test_non_dict_llm_response_does_not_crash(monkeypatch):
    engine = _engine(monkeypatch, {"success": True, "count": 1}, "unexpected")

    result = engine.perform_initial_learning(time_budget_minutes=10)

    assert result["goals_completed"] == 1
    assert result["llm_summaries"] == []
