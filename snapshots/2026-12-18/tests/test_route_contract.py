"""Task 10：统一动作请求/响应、显式签名适配与路由阶段诊断。"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from core.routing_contract import (
    ActionRequest,
    RouteCancelledError,
    RouteTrace,
    failure_result,
    invoke_handler,
)

CONTROLLER = Path(__file__).resolve().parent.parent / "core" / "ai_controller.py"
TYPE_ERROR_MESSAGE = "bug inside handler"
BUDGET_MESSAGE = "ASK_AI_BUDGET_EXHAUSTED"
SERVICE_ERROR = "write service exploded"
CHAT_FORBIDDEN = "business failure must not be converted to chat"
UNKNOWN_CHAT_FORBIDDEN = "unknown action must not enter chat"
DEFECT_MESSAGE = "missing internal symbol"
BUSINESS_ERROR = "service rejected request"


def _request(action: str = "chapter_writing", **overrides) -> ActionRequest:
    values = {
        "prompt": "写第三章",
        "action": action,
        "params": {"chapter_num": 3},
        "intent": {"primary_intent": action},
        "generation_mode": "continue",
        "plugin_result": None,
        "is_learning_mode": False,
        "ingress_message_id": "ingress-1",
    }
    values.update(overrides)
    return ActionRequest(**values)


def test_three_parameter_handler_is_bound_without_type_error_probe():
    calls = []

    def handler(prompt, params=None, generation_mode=None):
        calls.append((prompt, params, generation_mode))
        return {"success": True}

    outcome = invoke_handler(handler, _request(), requires_params=True)
    assert outcome.category == "completed"
    assert outcome.result == {"success": True}
    assert calls == [("写第三章", {"chapter_num": 3}, "continue")]
    assert outcome.signature_binding == "params+generation_mode"


def test_two_parameter_intent_result_alias_is_bound_explicitly():
    calls = []

    def handler(prompt, intent_result):
        calls.append((prompt, intent_result))
        return "ok"

    intent = {"primary_intent": "file_generation"}
    outcome = invoke_handler(handler, _request("file_generation", intent=intent))
    assert outcome.category == "completed"
    assert calls == [("写第三章", intent)]
    assert outcome.signature_binding == "intent_positional"


def test_intent_keyword_and_chat_optional_arguments_follow_signature():
    calls = []

    def intent_handler(prompt, intent):
        calls.append(intent)
        return {"action": "custom_setting"}

    intent = {"primary_intent": "custom_setting"}
    outcome = invoke_handler(intent_handler, _request("custom_setting", intent=intent),
                             requires_params=True)
    assert outcome.result["action"] == "custom_setting"
    assert calls == [intent]

    chat_calls = []

    def chat(prompt, plugin_result=None, is_learning_mode=False, intent=None):
        chat_calls.append((plugin_result, is_learning_mode, intent))
        return {"action": "chat"}

    chat_outcome = invoke_handler(chat, _request("chat"), requires_params=False)
    assert chat_outcome.category == "completed"
    assert chat_calls == [(None, False, None)]

    chat_calls.clear()
    chat_request = _request("chat", plugin_result={"ok": True}, is_learning_mode=True)
    invoke_handler(chat, chat_request, requires_params=False)
    assert chat_calls == [({"ok": True}, True, None)]


def test_kwargs_handler_receives_same_params_and_generation_mode():
    calls = []

    def handler(prompt, **kwargs):
        calls.append(kwargs)
        return {"success": True}

    params = {"chapter_num": 7, "word_count": 2000}
    request = _request("chapter_writing", params=params)
    outcome = invoke_handler(handler, request, requires_params=True)
    assert outcome.category == "completed"
    assert calls[0]["params"] is params
    assert calls[0]["generation_mode"] == "continue"
    assert "chapter_num" not in calls[0]


def test_business_type_error_is_not_retried_or_misclassified_as_signature():
    calls = []

    def broken(prompt):
        calls.append(prompt)
        raise TypeError(TYPE_ERROR_MESSAGE)

    outcome = invoke_handler(broken, _request("chat"))
    assert outcome.category == "handler_failure"
    assert outcome.result is None
    assert outcome.error == TYPE_ERROR_MESSAGE
    assert calls == ["写第三章"]
    assert outcome.attempts == 1


def test_internal_defect_is_distinct_from_business_handler_failure():
    def defect(prompt):
        del prompt
        raise NameError(DEFECT_MESSAGE)

    def business(prompt):
        del prompt
        raise RuntimeError(BUSINESS_ERROR)

    defect_outcome = invoke_handler(defect, _request("chapter_writing"))
    business_outcome = invoke_handler(business, _request("chapter_writing"))
    assert defect_outcome.category == "internal_defect"
    assert business_outcome.category == "handler_failure"
    response = failure_result(defect_outcome, "chapter_writing")
    assert response["status"] == "internal_defect"
    assert response["success"] is False


def test_missing_required_argument_is_contract_error_before_call():
    calls = []

    def invalid(prompt, required_extra, another_required):
        del prompt, required_extra, another_required
        calls.append("called")

    outcome = invoke_handler(invalid, _request("unknown"))
    assert outcome.category == "signature_mismatch"
    assert "another_required" in outcome.error
    assert calls == []


def test_cancel_and_budget_have_distinct_deterministic_results():
    def cancelled(prompt):
        del prompt
        message = "stop requested"
        raise RouteCancelledError(message)

    def budget(prompt):
        del prompt
        raise RuntimeError(BUDGET_MESSAGE)

    cancel_outcome = invoke_handler(cancelled, _request("chapter_writing"))
    budget_outcome = invoke_handler(budget, _request("chat"))
    assert cancel_outcome.category == "cancelled"
    assert budget_outcome.category == "budget_exhausted"
    cancel_response = failure_result(cancel_outcome, "chapter_writing")
    budget_response = failure_result(budget_outcome, "chat")
    assert cancel_response["status"] == "cancelled"
    assert cancel_response["action"] == "chapter_writing"
    assert budget_response["status"] == "budget_exhausted"
    assert budget_response["success"] is False


@pytest.mark.parametrize(("action", "method_name", "requires_params"), [
    ("auto_generation", "_handle_batch_generation", False),
    ("batch_generation", "_handle_batch_generation", False),
    ("chapter_evaluation", "_handle_chapter_evaluation", True),
    ("chapter_rewrite", "_handle_chapter_rewrite", True),
    ("chapter_writing", "_handle_chapter_writing", True),
    ("chat", "_handle_chat", False),
    ("continue_generation", "_handle_resume_task", True),
    ("custom_setting", "_handle_custom_setting", True),
    ("file_generation", "_handle_file_generation", True),
    ("outline_confirmation", "_handle_outline_confirmed", False),
    ("outline_generation", "_handle_outline_generation", False),
    ("outline_modification", "_handle_outline_modification", True),
    ("project_creation", "_handle_project_creation", False),
    ("setting_discussion", "_handle_chat", False),
])
def test_schema_handler_signature_binds_to_real_controller_methods(
        action, method_name, requires_params):
    from core.ai_controller import AIController

    host = AIController.__new__(AIController)
    method = getattr(host, method_name)
    request = _request(action)
    outcome = invoke_handler(method, request, requires_params=requires_params, dry_run=True)
    assert outcome.category == "completed"
    assert outcome.arguments["args"][0] == "写第三章"


def test_route_trace_records_inputs_outputs_short_circuit_and_modules():
    trace = RouteTrace()
    trace.record("early_routes", "core.ai_controller._ask_ai_early_routes",
                 inputs={"prompt": "确认"}, outputs={"hit": True, "action": "outline_confirmation"},
                 short_circuit=True, condition="hit=True")
    trace.record("dispatch", "core.routing_contract.invoke_handler",
                 inputs={"action": "outline_confirmation"}, outputs={"category": "completed"})
    stages = trace.as_dict()["stages"]
    assert [stage["name"] for stage in stages] == ["early_routes", "dispatch"]
    assert stages[0]["short_circuit"] is True
    assert stages[0]["short_circuit_condition"] == "hit=True"
    assert stages[0]["module"] == "core.ai_controller._ask_ai_early_routes"
    assert stages[0]["input_fields"] == ["prompt"]
    assert stages[1]["output_fields"] == ["category"]


def _controller_host(intent: dict[str, Any], handler, *, chat=None):
    from core.ai_controller import AIController

    logs: list[tuple[str, str]] = []
    registry = {intent["primary_intent"]: (handler, True)}
    if chat is not None:
        registry["chat"] = (chat, False)
    host: Any = AIController.__new__(AIController)
    host.__dict__.update({
        "logs": logs,
        "_action_registry": registry,
        "cognition_navigator": None,
        "current_intent_params": {},
        "current_cognition": {},
        "current_ingress_message_id": "",
        "interruption_handler": None,
        "_route_trace": None,
    })
    host._log = lambda msg, level="INFO": logs.append((level, msg))
    host._build_intent_context = dict
    host._invalidate_state_context_cache = lambda: None
    return host


def _patch_ask_ai_globals(monkeypatch, intent):
    import core.ai_controller as module

    monkeypatch.setattr(module, "_ask_ai_bootstrap", lambda self, prompt: None)
    monkeypatch.setattr(module, "_ask_ai_early_routes",
                        lambda *args, **kwargs: (False, None))
    monkeypatch.setattr(module, "_ask_ai_late_routes",
                        lambda *args, **kwargs: (False, None))
    monkeypatch.setattr(module, "_ask_ai_self_cognition_prompt", lambda self: "")
    monkeypatch.setattr(module, "_ask_ai_intent_analyze",
                        lambda *args, **kwargs: intent)


def test_ask_ai_handler_exception_returns_explicit_failure_without_chat(monkeypatch):
    from core.ai_controller import AIController

    intent = {"primary_intent": "chapter_writing", "extracted_params": {"chapter_num": 2},
              "generation_mode": "all"}

    def broken(prompt, params=None, generation_mode=None):
        del prompt, params, generation_mode
        raise RuntimeError(SERVICE_ERROR)

    def chat(prompt):
        del prompt
        raise AssertionError(CHAT_FORBIDDEN)

    host = _controller_host(intent, broken, chat=chat)
    _patch_ask_ai_globals(monkeypatch, intent)
    result = AIController.ask_ai(host, "写第二章")
    assert result["success"] is False
    assert result["action"] == "chapter_writing"
    assert result["error_type"] == "handler_failure"
    assert SERVICE_ERROR in result["error"]
    assert host._route_trace.as_dict()["outcome"]["category"] == "handler_failure"
    diagnostics = AIController.get_route_diagnostics(host)
    assert diagnostics["compat_bindings"] == []


def test_ask_ai_unknown_action_uses_capability_discovery_not_chat(monkeypatch):
    from core.ai_controller import AIController

    intent = {"primary_intent": "future_action", "extracted_params": {}, "generation_mode": "all"}

    def not_implemented(prompt, **kwargs):
        del prompt, kwargs
        return {"action": "capability_gap_recorded", "success": False}

    def chat(prompt):
        del prompt
        raise AssertionError(UNKNOWN_CHAT_FORBIDDEN)

    host = _controller_host(intent, chat, chat=chat)
    host._action_registry = {}
    host._handle_not_implemented = not_implemented
    host._handle_chat = chat
    _patch_ask_ai_globals(monkeypatch, intent)
    result = AIController.ask_ai(host, "做一件未注册的事")
    assert result["action"] == "capability_gap_recorded"
    assert result["success"] is False
    assert host._route_trace.as_dict()["outcome"]["handler"] == "not_implemented"


def _forbidden_dispatch_nodes(ask: ast.FunctionDef) -> list[str]:
    forbidden = []
    for node in ast.walk(ask):
        if not isinstance(node, ast.ExceptHandler):
            continue
        if node.type is not None and ast.unparse(node.type).endswith("TypeError"):
            forbidden.append(f"TypeError@{node.lineno}")
        chat_calls = [
            child.lineno for child in ast.walk(node)
            if isinstance(child, ast.Call)
            and isinstance(child.func, ast.Attribute)
            and child.func.attr == "_handle_chat"
        ]
        forbidden.extend(f"chat-in-except@{line}" for line in chat_calls)
    return forbidden


def test_ask_ai_source_has_no_type_error_probe_or_exception_chat_fallback():
    tree = ast.parse(CONTROLLER.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "AIController")
    ask = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "ask_ai")
    assert _forbidden_dispatch_nodes(ask) == []
    source = ast.unparse(ask)
    assert "route_request" in source
    assert "invoke_handler" in source


def test_dynamic_compatibility_default_deny_is_auditable():
    from core.ai_controller import AIController

    host: Any = AIController.__new__(AIController)
    host.__dict__["_route_compat_events"] = []
    assert AIController._dynamic_binding_allowed("missing_method") is False
    with pytest.raises(AttributeError):
        AIController.__getattr__(host, "missing_method")
    events = host._route_compat_events
    assert events[-1]["mechanism"] in {"module_function", "interface_adapter"}
    assert events[-1]["allowed"] is False
    assert AIController.get_route_diagnostics(host)["compat_bindings"] == events
