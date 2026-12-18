"""P341: malformed context rows must not break freeform prompt generation."""

from __future__ import annotations

from core.freeform_task_models import FreeformTask, TaskContext
from core.freeform_task_planner import FreeformTaskPlanner


class _Planner(FreeformTaskPlanner):
    def __init__(self):
        self._lock = __import__("threading").RLock()

    def estimate_word_budget(self, task):
        return {"opening": 100, "body": 800, "closing": 100, "buffer": 100}


def _task(context=None):
    return FreeformTask(
        title="测试", original_demand="写一段", context=context or TaskContext(),
    )


def test_prompt_skips_non_mapping_setting_and_constraint_rows():
    planner = _Planner()
    task = _task(TaskContext(
        setting_cards=[None, "bad", {"name": "沈舟", "content": "沉稳"}],
        constraints=[None, 7, {"name": "底线", "description": "不OOC"}],
        active_characters=[None, "沈舟"],
    ))

    prompt = planner.generate_task_prompt(task)

    assert "沈舟" in prompt
    assert "不OOC" in prompt


def test_prompt_none_context_uses_empty_context():
    planner = _Planner()
    task = _task()
    task.context = None

    prompt = planner.generate_task_prompt(task)

    assert "## 写作任务" in prompt
    assert "写一段" in prompt


def test_prompt_non_string_demand_and_summary_safe():
    planner = _Planner()
    task = _task(TaskContext(recent_content_summary=None, current_plot_point=7))
    task.original_demand = None

    prompt = planner.generate_task_prompt(task)

    assert "## 用户需求" in prompt


def test_subtask_prompt_direct_mode_with_none_plan_returns_empty():
    planner = _Planner()

    assert planner._generate_sub_task_prompts(_task()) == []
