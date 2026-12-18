"""自主学习步骤不得把空 LLM 输出或失败的代码执行记成成功。"""
from __future__ import annotations

from core.self_learning_steps_mixin import SelfLearningStepsMixin


def _mixin(knowledge_manager=None):
    engine = SelfLearningStepsMixin.__new__(SelfLearningStepsMixin)
    engine.knowledge_manager = knowledge_manager
    engine.log_callback = None
    return engine


def test_empty_llm_json_is_not_success(monkeypatch):
    monkeypatch.setattr(
        "core.self_learning_steps_mixin.call_ollama_safe",
        lambda *_args, **_kwargs: {"content": "{}"},
    )
    result = _mixin()._step_llm_general_learning("未知步骤", 9, {"user_request": "x"}, [])
    assert result["success"] is False
    assert "有效" in result["error"]


def test_llm_result_with_concrete_output_kept(monkeypatch):
    monkeypatch.setattr(
        "core.self_learning_steps_mixin.call_ollama_safe",
        lambda *_args, **_kwargs: {
            "content": '{"result":"已整理验证方法","learned_points":["先校验输入"]}',
        },
    )
    result = _mixin()._step_llm_general_learning("未知步骤", 9, {"user_request": "x"}, [])
    assert result["success"] is True
    assert result["learned_points"] == ["先校验输入"]


class _Knowledge:
    def __init__(self, candidates):
        self.candidates = candidates

    def search_knowledge(self, *_args, **_kwargs):
        return self.candidates


def test_failed_code_candidate_is_reported_as_failure(monkeypatch):
    class _Executor:
        def __init__(self, _log):
            pass

        def execute(self, _content, _label):
            return {"success": False, "error": "assertion failed"}

    monkeypatch.setattr("core.code_executor.CodeExecutor", _Executor)
    engine = _mixin(_Knowledge([{"content_type": "code", "content": "assert False"}]))
    result = engine._step_practice_verification({"user_request": "验证"}, [])
    assert result["success"] is False
    assert "未通过" in result["error"]
    assert result["attempts"][0]["success"] is False


def test_executor_exception_is_not_reported_as_no_code(monkeypatch):
    class _Executor:
        def __init__(self, _log):
            pass

        def execute(self, _content, _label):
            raise RuntimeError("sandbox unavailable")

    monkeypatch.setattr("core.code_executor.CodeExecutor", _Executor)
    engine = _mixin(_Knowledge([{"content_type": "code", "content": "print(1)"}]))
    result = engine._step_practice_verification({"user_request": "验证"}, [])
    assert result["success"] is False
    assert "sandbox unavailable" in result["attempts"][0]["error"]


def test_no_code_candidate_still_skips_without_fake_execution():
    engine = _mixin(_Knowledge([{"content_type": "text", "content": "笔记"}]))
    result = engine._step_practice_verification({"user_request": "验证"}, [])
    assert result["success"] is True
    assert "未发现可执行代码" in result["result"]
