"""P340: malformed optional ParsedDemand fields must not abort action planning."""

from __future__ import annotations

from core.user_demand_action_mixin import DemandActionBuildingMixin
from core.user_demand_models import DemandContext, DemandType, ParsedDemand


class _Planner(DemandActionBuildingMixin):
    def __init__(self):
        self._counter = 0

    def next_action(self):
        self._counter += 1
        return f"a{self._counter}"


def _demand(**changes):
    values = {
        "demand_type": DemandType.FREEFORM_TASK,
        "normalized_prompt": "继续",
        "plot_description": "剧情",
        "scene_description": "场景",
        "target_genre": "玄幻",
        "context": DemandContext(),
    }
    values.update(changes)
    return ParsedDemand(**values)


def test_freeform_none_prompt_does_not_crash():
    planner = _Planner()
    demand = _demand(normalized_prompt=None)
    actions = []

    planner._build_freeform_task_actions(demand, actions, planner.next_action)

    assert len(actions) == 1
    assert actions[0].action_target == ""


def test_setting_actions_skip_none_and_non_string_targets():
    planner = _Planner()
    demand = _demand(target_settings=[None, 7, "沉稳"])
    actions = []

    planner._build_setting_change_actions(demand, actions, planner.next_action)

    assert [a.action_target for a in actions] == ["沉稳"]


def test_deletion_plan_none_targets_does_not_crash():
    planner = _Planner()
    demand = _demand(deletion_targets=None)
    plan = []

    planner._plan_setting_deletion(demand, plan)

    assert plan


def test_genre_plan_none_context_and_settings_safe():
    planner = _Planner()
    demand = _demand(context=None, target_settings=None)
    plan = []

    planner._plan_genre_shift(demand, plan)

    assert len(plan) == 3


def test_custom_plot_none_description_does_not_crash():
    planner = _Planner()
    demand = _demand(plot_description=None)
    plan = []

    planner._plan_custom_plot(demand, plan)

    assert any("生成剧情内容" in item for item in plan)


def test_constraints_none_word_count_and_genre_safe():
    planner = _Planner()
    demand = _demand(target_word_count="bad", target_genre=None)

    constraints = planner._build_constraints(demand)

    assert constraints == []


def test_clarification_none_questions_normalized():
    planner = _Planner()
    demand = _demand(clarification_questions=None)
    actions = []

    planner._build_clarification_request_actions(demand, actions, planner.next_action)

    assert actions[0].action_params["questions"] == []
