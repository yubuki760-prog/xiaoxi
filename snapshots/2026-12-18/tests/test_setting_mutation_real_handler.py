"""setting 变更真实 handler/parser 集成回归（从 test_setting_mutation_persistence 外移）。"""

from __future__ import annotations

import json

import pytest

from core.ai_controller_demand_actions_mixin import AIDemandActionMixin
from core.ability_claim_authorization import (
    authorized_ability_text,
    first_authorized_ability_display,
)
from core.lore_plan_context import load_project_plan_context
from core.setting_card_manager import SettingCardManager
from core.setting_mutation_service import apply_setting_mutation, load_setting_ledger


@pytest.fixture(autouse=True)
def _reset_demand_parser_singleton():
    from core.user_demand_parser import UserDemandParser

    UserDemandParser.reset_instance()
    yield
    UserDemandParser.reset_instance()


def _isolated_parser():
    from core.user_demand_parser import UserDemandParser

    return UserDemandParser.get_instance()


def _project_with_character(tmp_path):
    SettingCardManager()._persist_ledger(tmp_path, {"setting_cards": [{
        "id": "character_linjiu", "name": "林旧", "card_type": "character",
        "entity_type": "character", "summary": "本书男主角，原名林旧。",
        "detail": {"summary": "本书男主角，原名林旧。"},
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


def test_real_handler_rename_uses_persisted_mutation_before_propagation(tmp_path, monkeypatch):
    import core.ai_controller_demand_actions_mixin as actions

    _project_with_character(tmp_path)
    card = load_setting_ledger(tmp_path)["setting_cards"][0]
    host = _Host(tmp_path, [card])

    class _Propagator:
        def submit_change(self, **kwargs):
            host.propagated.append(kwargs["content"].get("name"))
            return {"setting_id": kwargs["setting_id"], "content": kwargs["content"]}

        def analyze_impact(self, change):
            return {}

        def suggest_affected_settings(self, change):
            return []

        def generate_propagation_plan(self, change):
            return {}

        def propagate_change(self, change):
            assert load_setting_ledger(tmp_path)["setting_cards"][0]["name"] == "林澈"
            return {"detection_ok": True, "conflicts": []}

    monkeypatch.setattr(actions, "_setting_change_fetch_plan", lambda _self, _task: ({}, str(tmp_path)))
    monkeypatch.setattr(actions, "_setting_change_fetch_cards", lambda _self, _prompt, _dir: ([card], None))
    monkeypatch.setattr("core.setting_change_propagator.get_setting_change_propagator", lambda: _Propagator())
    monkeypatch.setattr("core.setting_version_tracker.get_tracker", lambda: None)

    response = host._handle_setting_change_request(
        "把林旧改成林澈",
        {"demand_type": "SETTING_CHANGE", "target_setting": "林旧", "change_description": "把林旧改成林澈"},
    )

    assert response["success"] is True
    assert host.propagated == ["林澈"]
    assert load_setting_ledger(tmp_path)["setting_cards"][0]["name"] == "林澈"


def test_real_parser_delete_target_and_lowercase_type_really_deletes(tmp_path, monkeypatch):
    import core.ai_controller_demand_actions_mixin as actions

    _project_with_character(tmp_path)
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
            assert load_setting_ledger(tmp_path)["setting_cards"] == []
            return {"detection_ok": True, "conflicts": []}

    monkeypatch.setattr(actions, "_setting_change_fetch_plan", lambda _self, _task: ({}, str(tmp_path)))
    monkeypatch.setattr(actions, "_setting_change_fetch_cards", lambda _self, _prompt, _dir: ([card], None))
    monkeypatch.setattr("core.setting_change_propagator.get_setting_change_propagator", lambda: _Propagator())
    monkeypatch.setattr("core.setting_version_tracker.get_tracker", lambda: None)
    parsed = _isolated_parser().parse_demand("删除林旧")

    response = host._handle_setting_change_request("删除林旧", parsed)

    assert response["success"] is True, response
    assert response["explanation"].startswith("✅")
    assert load_setting_ledger(tmp_path)["setting_cards"] == []


def test_real_parser_add_target_and_chapter_negation_are_safe():
    parser = _isolated_parser()
    added = parser.parse_demand("新增角色林澈", {"task_status": "in_progress"})
    assert added.target_settings == ["林澈"]

    negated = parser.parse_demand("不要写第3章，写第4章", {"task_status": "in_progress"})
    assert negated.deletion_targets == []


# GI-20261216-230404：设定变更后 task_plan/project_plan 内嵌授权快照必须同步失效。
def _ability_card() -> dict:
    return {
        "id": "ability_paused", "name": "时间暂停", "card_type": "ability",
        "entity_type": "ability", "summary": "可让局部时间流速变缓。",
        "detail": {"summary": "可让局部时间流速变缓。", "abilities": ["时间暂停"],
                   "rules": ["可暂停10秒"]},
        "retrieval": {"aliases": ["时停"]},
    }


def _project_with_ability(tmp_path):
    ledger = {"setting_cards": [_ability_card()], "updated_at": "2026-01-01T00:00:00"}
    system = tmp_path / "system"
    system.mkdir(exist_ok=True)
    (system / "setting_ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False), encoding="utf-8")
    task_plan = {"setting_cards": [_ability_card()], "setting_ledger": json.loads(json.dumps(ledger))}
    (system / "task_plan_state.json").write_text(
        json.dumps(task_plan, ensure_ascii=False), encoding="utf-8")
    plan = {
        "power_system": {"时间暂停": "角色可让局部时间暂停10秒。"},
        "setting_cards": [_ability_card()],
        "setting_ledger": json.loads(json.dumps(ledger)),
    }
    (tmp_path / "project_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def _task_plan_ability_text(root) -> str:
    task_plan = json.loads(
        (root / "system" / "task_plan_state.json").read_text(encoding="utf-8-sig"))
    task_plan["project_dir"] = str(root)
    return authorized_ability_text(task_plan)


def test_delete_ability_invalidates_stale_plan_authorization(tmp_path):
    root = _project_with_ability(tmp_path)
    result = apply_setting_mutation(
        root, operation="DELETE", setting_id="ability_paused",
        target_card={"id": "ability_paused", "name": "时间暂停", "card_type": "ability"},
        target_setting="时间暂停", description="删除时间暂停",
    )
    assert result["success"] is True, result

    text = _task_plan_ability_text(root)
    assert "时间暂停" not in text, "task_plan/project_plan 旧快照仍在授权已删除能力"
    assert "时停" not in text
    assert first_authorized_ability_display(
        {}, "他发动时间暂停，全场静止。", text) is False
    plan_context = load_project_plan_context(root)
    assert not any("时间暂停" in item for item in plan_context["authorized_abilities"])


def test_modify_rule_invalidates_old_rule_authorization(tmp_path):
    root = _project_with_ability(tmp_path)
    result = apply_setting_mutation(
        root, operation="MODIFY", setting_id="ability_paused",
        target_card={"id": "ability_paused", "name": "时间暂停", "card_type": "ability"},
        target_setting="时间暂停", description="把时间暂停的规则改成只能暂停2秒",
    )
    assert result["success"] is True, result

    text = _task_plan_ability_text(root)
    assert "可暂停10秒" not in text, "旧规则仍停留在计划快照里被授权"
    assert "只能暂停2秒" in text


def test_stale_project_plan_snapshot_does_not_override_new_ledger(tmp_path):
    root = _project_with_ability(tmp_path)
    # 能力已从最新 ledger 移除，但 project_plan.json 仍是含旧能力的过期快照
    (root / "system" / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": [], "updated_at": "2026-01-02T00:00:00"},
                   ensure_ascii=False),
        encoding="utf-8",
    )

    plan_context = load_project_plan_context(root)
    assert not any("时间暂停" in item for item in plan_context["authorized_abilities"])
    assert not any("时停" in item for item in plan_context["authorized_abilities"])


