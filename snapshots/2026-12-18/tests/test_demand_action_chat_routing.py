"""真实动作、普通聊天与本地问答的需求路由回归；原样外移。"""
from __future__ import annotations

import types

from core.ai_controller import _pre_intent_demand_route
from core.user_demand_parser import ConfidenceLevel, DemandType
from tests.test_demand_route_fidelity import _StubHandlerHost, _demand, _route_with

def test_real_action_types_are_registered_and_single_action_uses_ledger(monkeypatch, tmp_path):
    from core.ai_controller import _run_combined_demand_if_needed
    from core.user_demand_parser import DemandAction

    calls = []
    parsed = _demand(
        DemandType.CUSTOM_PLOT,
        actions=[DemandAction(action_id="a1", action_type="generate_plot")],
    )

    class Planner:
        def get_plan(self, task_id):
            return {"project_dir": str(tmp_path)}

    host = _StubHandlerHost()
    host.task_planner = Planner()
    host.current_task_id = "t1"
    host._handle_freeform_writing = lambda prompt, demand: calls.append(("writing", prompt)) or {
        "action": "freeform_writing", "explanation": "正文已生成",
    }

    handled, response = _run_combined_demand_if_needed(host, "写战斗", parsed, "custom_plot")
    assert handled is True
    assert calls == [("writing", "写战斗")]
    assert response["action"] == "freeform_writing"
    assert response["explanation"] == "正文已生成"
    assert response["demand_status"] == "done"


def test_single_word_action_uses_manifest_effect_key(monkeypatch, tmp_path):
    from core.ai_controller import _run_combined_demand_if_needed
    from core.plan_manifest import PlanManifestStore
    from core.user_demand_parser import DemandAction

    store = PlanManifestStore(tmp_path)
    store.create(
        task_id="t1", values={"total_word_count": 100000, "words_per_chapter": 2500, "total_chapters": 40},
        sources={},
    )
    parsed = _demand(
        DemandType.WORD_COUNT_TARGET, demand_id="d1", target_word_count=300000,
        actions=[DemandAction(
            action_id="a1", action_type="set_word_count_target",
            action_params={"target": 300000},
        )],
    )

    class Planner:
        def get_plan(self, task_id):
            return {"project_dir": str(tmp_path), "task_id": "t1"}

    host = _StubHandlerHost()
    host.task_planner = Planner()
    host.current_task_id = "t1"
    host.current_project_dir_path = str(tmp_path)

    def consume(demand):
        assert demand.demand_id == "d1"
        store.apply_effect(
            expected_revision=1, effect_key="d1:change_total_words",
            effect={"target": 300000},
            values={"total_word_count": 300000, "words_per_chapter": 10000, "total_chapters": 30},
        )
        return True

    host._word_count_target_consume = consume
    handled, response = _run_combined_demand_if_needed(host, "改30w", parsed, "word_count_target")
    assert handled is True
    assert response["demand_status"] == "done"
    assert len((store.load() or {}).get("applied_effects") or []) == 1


def test_uncertain_generic_clarification_does_not_preempt_normal_chat(monkeypatch):
    parsed = _demand(
        DemandType.FREEFORM_TASK, confidence=ConfidenceLevel.UNCERTAIN,
        unrecognized=[
            {"type": "needs_clarification", "message": "您对字数有要求吗？"},
        ],
    )
    host, result = _route_with(monkeypatch, parsed, "你好")

    assert result is None
    assert host._last_parse_warnings == []


def test_generic_uncertain_chat_calls_chat_handler_without_writing_calibration(monkeypatch):
    from core.demand_route_policy import route_parsed_demand

    parsed = _demand(
        DemandType.FREEFORM_TASK, confidence=ConfidenceLevel.UNCERTAIN,
        unrecognized=[{"type": "needs_clarification", "message": "您对字数有要求吗？"}],
    )
    calls = []
    host = types.SimpleNamespace(
        _last_parse_warnings=[{"type": "old"}],
        _log=lambda *a, **k: None,
        _handle_chat=lambda prompt: calls.append(prompt) or {"action": "chat", "explanation": "你好"},
    )

    result = route_parsed_demand(
        host, "你好", parsed, run_combined=lambda *a: None,
        dispatch_single=lambda *a: None,
    )

    assert result == (True, {"action": "chat", "explanation": "你好"})
    assert calls == ["你好"]
    assert host._last_parse_warnings == []


def test_task_bearing_uncertain_prompt_is_not_forced_to_plain_chat(monkeypatch):
    from core.demand_route_policy import route_parsed_demand

    parsed = _demand(
        DemandType.FREEFORM_TASK, confidence=ConfidenceLevel.UNCERTAIN,
        unrecognized=[{"type": "needs_clarification", "message": "您对字数有要求吗？"}],
    )
    calls = []
    host = types.SimpleNamespace(
        _last_parse_warnings=[], _log=lambda *a, **k: None,
        _handle_chat=lambda prompt: calls.append(prompt),
    )

    result = route_parsed_demand(
        host, "继续写", parsed, run_combined=lambda *a: None,
        dispatch_single=lambda *a: None,
    )

    assert result is None
    assert calls == []


def test_pure_local_action_runs_before_low_confidence_clarification(monkeypatch):
    parsed = _demand(
        DemandType.FREEFORM_TASK, confidence=ConfidenceLevel.LOW,
        unrecognized=[{"type": "needs_clarification", "message": "您对字数有要求吗？"}],
    )
    host = _StubHandlerHost()
    local = {"action": "chat", "explanation": "现在是 20:00", "need_confirm": False}
    host._detect_actions = lambda prompt: ["get_time"]
    host._ask_ai_lightweight_actions = lambda prompt: (True, local)
    monkeypatch.setattr(
        "core.user_demand_parser.UserDemandParser.get_instance",
        staticmethod(lambda: types.SimpleNamespace(parse_demand=lambda p, s=None: parsed)),
    )

    result = _pre_intent_demand_route(host, "现在几点")

    assert result == (True, local)
    assert host._last_parse_warnings == []


def test_ingress_id_flows_from_ask_ai_to_parser(monkeypatch):
    captured = {}

    class Parser:
        def parse_demand(self, prompt, state=None, **kwargs):
            captured.update(kwargs)
            return None

    monkeypatch.setattr(
        "core.user_demand_parser.UserDemandParser.get_instance", staticmethod(lambda: Parser()),
    )
    host = _StubHandlerHost()
    host.current_task_id = "t1"
    host.current_project_id = "p1"
    host.current_task_status = "writing"
    host._pending_stage = None
    from core.ai_controller import _pre_intent_demand_route

    assert _pre_intent_demand_route(host, "你好", ingress_message_id="msg-9") is None
    assert captured["ingress_message_id"] == "msg-9"
