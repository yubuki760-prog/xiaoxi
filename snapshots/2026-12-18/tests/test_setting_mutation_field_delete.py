# -*- coding: utf-8 -*-
"""字段级设定删除真实 handler/parser 回归（GI-20261216-183103-221000）。

从 test_setting_mutation_real_handler 外移（体积红线：净增 >100 行须按职责拆模块）：
字段级删除（性格/能力/目标）只删字段条目保留卡；未识别字段（武器）或字段值不存在
必须拒绝整卡删除；结构化目标（无字段词）与 planning 语义一致。
"""
from __future__ import annotations

import pytest

from core.ai_controller_demand_actions_mixin import AIDemandActionMixin
from core.setting_card_manager import SettingCardManager
from core.setting_mutation_service import load_setting_ledger


@pytest.fixture(autouse=True)
def _reset_demand_parser_singleton():
    from core.user_demand_parser import UserDemandParser

    UserDemandParser.reset_instance()
    yield
    UserDemandParser.reset_instance()


def _isolated_parser():
    from core.user_demand_parser import UserDemandParser

    return UserDemandParser.get_instance()


def _project_with_fields(tmp_path):
    SettingCardManager()._persist_ledger(tmp_path, {"setting_cards": [{
        "id": "character_linjiu", "name": "林旧", "card_type": "character",
        "entity_type": "character", "summary": "本书男主角，原名林旧。",
        "detail": {"summary": "本书男主角，原名林旧。",
                   "traits": ["沉默寡言"], "abilities": ["火球术", "时间暂停"], "goals": ["寻找妹妹"]},
        "retrieval": {"aliases": ["林旧"]},
    }]})
    return tmp_path


class _Host(AIDemandActionMixin):
    current_task_id = "task-1"

    def __init__(self, project_dir, cards):
        self.project_dir = str(project_dir)
        self.cards = cards
        self.propagated = []

    def _get_current_task_id(self):
        return self.current_task_id

    def _log(self, *_args, **_kwargs):
        pass


def test_real_handler_field_delete_keeps_card_and_updates_field(tmp_path, monkeypatch):
    import core.ai_controller_demand_actions_mixin as actions

    _project_with_fields(tmp_path)
    card = load_setting_ledger(tmp_path)["setting_cards"][0]
    host = _Host(tmp_path, [card])

    class _Propagator:
        def submit_change(self, **kwargs):
            return {"setting_id": kwargs["setting_id"], "content": kwargs["content"]}

        def analyze_impact(self, change):
            return {}

        def suggest_affected_settings(self, change):
            return []

        def generate_propagation_plan(self, change):
            return {}

        def propagate_change(self, change):
            return {"detection_ok": True, "conflicts": []}

    monkeypatch.setattr(actions, "_setting_change_fetch_plan", lambda _self, _task: ({}, str(tmp_path)))
    monkeypatch.setattr(actions, "_setting_change_fetch_cards", lambda _self, _prompt, _dir: ([card], None))
    monkeypatch.setattr("core.setting_change_propagator.get_setting_change_propagator", lambda: _Propagator())
    monkeypatch.setattr("core.setting_version_tracker.get_tracker", lambda: None)
    parsed = _isolated_parser().parse_demand("删除林旧的性格")

    response = host._handle_setting_change_request("删除林旧的性格", parsed)

    assert response["success"] is True, response
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1, "真实 handler 误删整卡"
    assert cards[0]["name"] == "林旧"
    assert not cards[0]["detail"].get("traits")


# GI-20261216-221000：字段限定删除只删字段条目；未识别/不存在字段拒绝整卡删除。
def _field_delete_host(tmp_path, monkeypatch):
    import core.ai_controller_demand_actions_mixin as actions

    _project_with_fields(tmp_path)
    card = load_setting_ledger(tmp_path)["setting_cards"][0]
    host = _Host(tmp_path, [card])

    class _Propagator:
        def submit_change(self, **kwargs):
            return {"setting_id": kwargs["setting_id"], "content": kwargs["content"]}

        def analyze_impact(self, change):
            return {}

        def suggest_affected_settings(self, change):
            return []

        def generate_propagation_plan(self, change):
            return {}

        def propagate_change(self, change):
            return {"detection_ok": True, "conflicts": []}

    monkeypatch.setattr(actions, "_setting_change_fetch_plan", lambda _self, _task: ({}, str(tmp_path)))
    monkeypatch.setattr(actions, "_setting_change_fetch_cards", lambda _self, _prompt, _dir: ([card], None))
    monkeypatch.setattr("core.setting_change_propagator.get_setting_change_propagator", lambda: _Propagator())
    monkeypatch.setattr("core.setting_version_tracker.get_tracker", lambda: None)
    return host


@pytest.mark.parametrize("prompt,field", [
    ("删除林旧的能力", "abilities"),
    ("去掉林旧的目标", "goals"),
])
def test_real_handler_field_delete_ability_and_goal_keep_card(tmp_path, monkeypatch, prompt, field):
    host = _field_delete_host(tmp_path, monkeypatch)
    parsed = _isolated_parser().parse_demand(prompt)
    from core.user_demand_models import DemandType
    assert parsed.demand_type == DemandType.SETTING_DELETION, parsed.demand_type

    response = host._handle_setting_change_request(prompt, parsed)

    assert response["success"] is True, response
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1, "字段限定删除误删整卡"
    assert not cards[0]["detail"].get(field)


def test_real_handler_structured_target_field_delete_keeps_card(tmp_path, monkeypatch):
    host = _field_delete_host(tmp_path, monkeypatch)
    parsed = _isolated_parser().parse_demand("删除林旧的性格")
    parsed.target_settings = ["林旧"]  # 模拟结构化/LLM 准确目标

    response = host._handle_setting_change_request("删除林旧的性格", parsed)

    assert response["success"] is True, response
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1, "结构化目标字段删除误删整卡"
    assert not cards[0]["detail"].get("traits")


@pytest.mark.parametrize("prompt", ["删除林旧的武器", "删除林旧的能力：御剑术"])
def test_real_handler_unrecognized_or_absent_field_refuses_card_removal(tmp_path, monkeypatch, prompt):
    host = _field_delete_host(tmp_path, monkeypatch)
    parsed = _isolated_parser().parse_demand(prompt)
    parsed.target_settings = ["林旧"]

    response = host._handle_setting_change_request(prompt, parsed)

    assert response.get("success") is not True, response
    cards = load_setting_ledger(tmp_path)["setting_cards"]
    assert len(cards) == 1, "不存在/未识别字段删除误删整卡"
    assert cards[0]["detail"].get("abilities"), "误删了已有能力条目"
