# tests/test_demand_route_fidelity.py
# §4-1 修复回归：V7.15-1 灵活需求路由死链（大小写错配）修复守护。
# 覆盖：demand_type/confidence 归一、genre_shift/word_count_target 消费可达、
# handler 调用签名、无执行器类型的显式回退、枚举值契约。
# 依据：test_output/§4-1_核实报告_需求动作死链.md

from __future__ import annotations

import types

from core.ai_controller import _pre_intent_demand_route
from core.user_demand_parser import ConfidenceLevel, DemandType, ParsedDemand


class _StubHandlerHost:
    """路由所需的 self 桩：记录 handler 调用参数，返回哨兵结果。"""

    def __init__(self):
        self.calls: list[tuple] = []
        self._log = lambda *a, **k: None

    def _handle_freeform_writing(self, user_prompt, parsed_demand=None, **kwargs):
        self.calls.append(("freeform", user_prompt, parsed_demand))
        return {"action": "freeform_writing"}

    def _handle_setting_change_request(self, user_prompt, parsed_demand=None, **kwargs):
        self.calls.append(("setting_change", user_prompt, parsed_demand))
        return {"action": "setting_change_request"}

    def _handle_genre_shift_request(self, user_prompt, parsed_demand=None, **kwargs):
        self.calls.append(("genre_shift", user_prompt, parsed_demand))
        return {"action": "genre_shift_request"}

    def _word_count_target_consume(self, parsed_demand):
        self.calls.append(("word_count_target", parsed_demand))


def _route_with(monkeypatch, parsed: ParsedDemand, prompt: str = "测试需求", project_dir: str = ""):
    stub_parser = types.SimpleNamespace(parse_demand=lambda p, s=None: parsed)
    monkeypatch.setattr(
        "core.user_demand_parser.UserDemandParser.get_instance",
        staticmethod(lambda: stub_parser),
    )
    host = _StubHandlerHost()
    if project_dir:
        host.current_project_dir_path = project_dir
    result = _pre_intent_demand_route(host, prompt)
    return host, result


def _demand(dtype: DemandType, confidence: ConfidenceLevel = ConfidenceLevel.HIGH, **kw) -> ParsedDemand:
    return ParsedDemand(demand_type=dtype, confidence=confidence, **kw)


# ---------- 需求漂移主诉求：换题材 / 改字数 可达 ----------

def test_genre_shift_route_reaches_handler(monkeypatch):
    parsed = _demand(DemandType.GENRE_SHIFT, target_genre="科幻")
    host, result = _route_with(monkeypatch, parsed, "把题材换成科幻")
    assert result is not None and result[0] is True
    assert result[1]["action"] == "genre_shift_request"
    assert ("genre_shift", "把题材换成科幻", parsed) in host.calls


def test_genre_shift_high_confidence_not_dropped(monkeypatch):
    """同族错配回归：confidence=HIGH（字符串 'high'）曾被枚举比较丢弃。"""
    parsed = _demand(DemandType.GENRE_SHIFT, confidence=ConfidenceLevel.HIGH)
    _, result = _route_with(monkeypatch, parsed)
    assert result is not None, "HIGH 置信度需求不得被置信度守卫丢弃"


def test_word_count_target_route_reaches_consumer(monkeypatch):
    parsed = _demand(DemandType.WORD_COUNT_TARGET, confidence=ConfidenceLevel.MEDIUM,
                     target_word_count=300000)
    host, result = _route_with(monkeypatch, parsed, "改成30万字")
    assert result is not None and result[0] is True
    assert result[1]["action"] == "word_count_target"
    assert ("word_count_target", parsed) in host.calls


def test_word_count_target_result_is_dict_not_none(monkeypatch):
    """§4① 消费修复回归：曾 return True, None（消费函数返回 None 被透传）。"""
    parsed = _demand(DemandType.WORD_COUNT_TARGET, confidence=ConfidenceLevel.MEDIUM)
    _, result = _route_with(monkeypatch, parsed)
    assert isinstance(result[1], dict), "路由结果必须是 dict，不得透传 None"


def test_pre_intent_route_returns_visible_clarification_for_low_confidence_warnings(monkeypatch):
    from core.ai_controller_routing_helpers import _ask_ai_pre_intent_routes

    parsed = _demand(
        DemandType.FREEFORM_TASK, confidence=ConfidenceLevel.LOW,
        demand_id="d-visible-warning",
        unrecognized=[{"type": "needs_clarification", "message": "请说明目标章节"}],
    )
    host, _result = _route_with(monkeypatch, parsed)
    host.reasoning_engine = None
    host.preference_learner = None
    host.current_project_id = None

    handled, response = _ask_ai_pre_intent_routes(host, "帮我改一下", ingress_message_id="m1")

    assert handled is True
    assert response["need_confirm"] is True
    assert "请说明目标章节" in response["explanation"]
    assert response["parse_warnings"][0]["type"] == "needs_clarification"
    assert host._last_parse_warnings == []


def test_parse_warnings_persist_before_unknown_demand_fallback(monkeypatch, tmp_path):
    from core.demand_action_store import DemandActionStore

    warning = {"type": "needs_clarification", "message": "请说明目标章节", "status": "pending"}
    parsed = _demand(
        DemandType.FREEFORM_TASK, confidence=ConfidenceLevel.LOW,
        demand_id="d-warning", parse_path="llm", ingress_message_id="msg-warning",
        unrecognized=[warning],
    )
    _, result = _route_with(monkeypatch, parsed, project_dir=str(tmp_path))

    assert result is None
    record = DemandActionStore(tmp_path).get_parse_warnings("d-warning")
    assert record is not None
    assert record["warnings"] == [warning]
    assert record["parse_path"] == "llm"
    assert record["ingress_message_id"] == "msg-warning"


# ---------- 同批分支自洽：签名与既有 handler 对齐 ----------

def test_freeform_handler_receives_prompt_and_demand(monkeypatch):
    """调用签名回归：曾把 parsed_demand 位置传给 user_prompt 形参。"""
    parsed = _demand(DemandType.FREEFORM_TASK)
    host, result = _route_with(monkeypatch, parsed, "随便写一段")
    assert result is not None
    assert ("freeform", "随便写一段", parsed) in host.calls


def test_custom_plot_dispatches_to_freeform_handler(monkeypatch):
    """CUSTOM_PLOT 曾路由到不存在的 _handle_custom_plot_request。"""
    parsed = _demand(DemandType.CUSTOM_PLOT, plot_description="主角登顶")
    host, result = _route_with(monkeypatch, parsed)
    assert result is not None
    assert any(c[0] == "freeform" for c in host.calls)


def test_setting_change_dispatches_to_handler(monkeypatch):
    parsed = _demand(DemandType.SETTING_CHANGE)
    host, result = _route_with(monkeypatch, parsed, "把金手指改成系统流")
    assert result is not None
    assert any(c[0] == "setting_change" for c in host.calls)


# ---------- 显式回退（无执行器不伪装）与守卫 ----------

def test_rewrite_specific_falls_back_explicitly(monkeypatch):
    parsed = _demand(DemandType.REWRITE_SPECIFIC)
    _, result = _route_with(monkeypatch, parsed, "改写第三章")
    assert result is None, "无执行器类型应显式回退标准意图识别（返回 None）"


def test_low_confidence_skipped(monkeypatch):
    parsed = _demand(DemandType.GENRE_SHIFT, confidence=ConfidenceLevel.LOW)
    _, result = _route_with(monkeypatch, parsed)
    assert result is None


# ---------- 枚举值契约：钉死归一口径，防再次大小写漂移 ----------

def test_demand_type_values_are_lowercase():
    assert DemandType.GENRE_SHIFT.value == "genre_shift"
    assert DemandType.WORD_COUNT_TARGET.value == "word_count_target"
    assert DemandType.CUSTOM_PLOT.value == "custom_plot"
    assert DemandType.FREEFORM_TASK.value == "freeform_task"


def test_parsed_demand_get_normalizes_enum_to_value():
    parsed = _demand(DemandType.GENRE_SHIFT)
    assert parsed.get("demand_type") == "genre_shift"
    assert parsed.get("confidence") == "high"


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
