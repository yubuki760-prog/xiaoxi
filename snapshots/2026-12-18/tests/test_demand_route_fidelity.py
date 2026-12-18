# tests/test_demand_route_fidelity.py
# §4-1 修复回归：V7.15-1 灵活需求路由死链（大小写错配）修复守护。
# 覆盖：demand_type/confidence 归一、genre_shift/word_count_target 消费可达、
# handler 调用签名、无执行器类型的显式回退、枚举值契约。
# 依据：test_output/§4-1_核实报告_需求动作死链.md

from __future__ import annotations

import types

import pytest

from core.ai_controller import _pre_intent_demand_route
from core.user_demand_parser import ConfidenceLevel, DemandType, ParsedDemand, UserDemandParser


@pytest.fixture(autouse=True)
def _reset_demand_parser_singleton():
    UserDemandParser.reset_instance()
    yield
    UserDemandParser.reset_instance()


class _StubHandlerHost:
    """路由所需的 self 桩：记录 handler 调用参数，返回哨兵结果。"""

    def __init__(self):
        self.calls: list[tuple] = []
        self.current_project_dir_path = ""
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
    assert result is not None
    assert result[0] is True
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
    assert result is not None
    assert result[0] is True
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


def test_explicit_rename_separates_old_target_from_new_name():
    parser = UserDemandParser.get_instance()
    cases = {
        "把主角改成林澈": "主角",
        "把林旧改成林澈": "林旧",
        "把主角的名字改成林澈": "主角",
        "把“林旧”改成“林澈”": "林旧",
        "把主角“林旧”的名字改成“林澈”": "林旧",
    }
    for prompt, expected in cases.items():
        demand = parser.parse_demand(prompt)
        assert demand.demand_type == DemandType.SETTING_CHANGE, (prompt, demand.demand_type)
        assert demand.target_settings[:1] == [expected], (prompt, demand.target_settings)

    word_count = parser.parse_demand("把总字数改成40万")
    assert word_count.demand_type == DemandType.WORD_COUNT_TARGET
    assert word_count.target_word_count == 400000


# ---------- 显式回退（无执行器不伪装）与守卫 ----------

def test_rewrite_specific_falls_back_explicitly(monkeypatch):
    parsed = _demand(DemandType.REWRITE_SPECIFIC)
    _, result = _route_with(monkeypatch, parsed, "改写第三章")
    assert result is None, "无执行器类型应显式回退标准意图识别（返回 None）"


def test_explicit_chapter_continuation_bypasses_freeform_dispatch(monkeypatch):
    parsed = _demand(DemandType.CONTINUATION, confidence=ConfidenceLevel.MEDIUM)
    _, result = _route_with(monkeypatch, parsed, prompt="接着写第6章")
    assert result is None


def test_chapter_scene_continuation_remains_freeform(monkeypatch):
    parsed = _demand(DemandType.CONTINUATION, confidence=ConfidenceLevel.MEDIUM)
    _host, result = _route_with(monkeypatch, parsed, prompt="接着写第6章的雨夜重逢场景")
    assert result is not None
    assert result[0] is True
    assert result[1]["action"] == "freeform_writing"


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


def test_decimal_and_explicit_total_word_counts_are_not_orders_of_magnitude_wrong():
    parser = UserDemandParser.get_instance()
    assert parser.extract_word_count_target("写1.5万字左右") == 15000
    assert parser.extract_word_count_target("写0.5万字") == 5000
    assert parser.extract_word_count_target("写0.25万字") == 2500
    assert parser.extract_word_count_target("把总字数改成50万，每章3000字") == 500000
    assert parser.extract_word_count_target("写3章，每章2500字，共一万字") == 10000


def test_chapter_count_and_range_are_not_word_count_targets():
    parser = UserDemandParser.get_instance()
    assert parser.extract_word_count_target("写3-5章") is None
    assert parser.extract_word_count_target("写第3到第5章") is None


def test_writing_three_chapters_with_each_chapter_words_is_not_total_word_setting():
    parsed = UserDemandParser.get_instance().parse_demand(
        "写3章，每章2500字", {"task_status": "in_progress"}
    )
    assert parsed.target_word_count == 2500
    assert DemandType.WORD_COUNT_TARGET not in parsed.demand_types
    assert any(action.action_type != "set_word_count_target" for action in parsed.actions)
