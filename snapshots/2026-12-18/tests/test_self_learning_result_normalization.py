"""首次学习流程对结构化 detail 与非 dict LLM 响应保持健壮。"""

from __future__ import annotations

from core.self_learning_engine import SelfLearningEngine
from core.self_learning_execution_mixin import SelfLearningExecutionMixin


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


def _execution(monkeypatch, step_result):
    engine = object.__new__(SelfLearningExecutionMixin)
    engine.knowledge_manager = None
    engine._log = lambda *_args, **_kwargs: None
    engine._execute_learning_step = lambda *_args: dict(step_result)
    engine._save_learning_log = lambda entry: saved.append(entry)
    engine._update_strategy_success_rate = lambda *_args: None
    saved = []
    return engine, saved


def test_timeout_with_unexecuted_steps_is_failure(monkeypatch):
    engine, saved = _execution(monkeypatch, {"success": True, "result": "ok"})
    now = [1000.0]
    calls = [0]

    def run_step(*_args):
        calls[0] += 1
        if calls[0] == 3:
            now[0] = 1301.0
        return {"success": True, "result": "ok"}

    engine._execute_learning_step = run_step
    monkeypatch.setattr("core.self_learning_execution_mixin.time.time", lambda: now[0])
    result = engine.execute_learning(
        {"user_request": "验证超时"}, {"id": "m1", "steps": ["一", "二", "三", "四", "五"]}, [],
    )
    assert result["success"] is False
    assert len(result["steps_completed"]) == 3
    assert any("超时" in error for error in result["errors"])
    assert saved[-1]["end_time"]


def test_empty_strategy_is_finalized_and_logged(monkeypatch):
    engine, saved = _execution(monkeypatch, {"success": True})
    result = engine.execute_learning(
        {"user_request": "空策略"}, {"id": "empty", "steps": []}, [],
    )
    assert result["success"] is False
    assert result["end_time"] is not None
    assert len(saved) == 1
