"""Freeform writing ingress must honor planner task and result contracts."""

from __future__ import annotations

import json
from types import SimpleNamespace

from core.ai_controller_demand_actions_mixin import AIDemandActionMixin
from core.event_bus import Event
from core.freeform_task_models import FreeformTask, TaskResult, TaskType


class _Planner:
    def __init__(self, task, feasibility=None):
        self.task = task
        self.feasibility = feasibility or {"feasible": True, "issues": []}
        self.results = []

    def plan_freeform_task(self, _prompt, _state):
        return self.task

    def validate_task_feasibility(self, _task):
        return self.feasibility

    def get_compatible_generation_request(self, _task):
        return {"word_count": 1200}

    def record_task_result(self, task, result):
        self.results.append((task, result))


class _Controller:
    current_task_id = "task-1"
    current_ingress_message_id = ""

    def __init__(self):
        self.logs = []
        self.generation_calls = []
        self.chapter_generator = SimpleNamespace(generate_chapter=self._generate)

    def _generate(self, **kwargs):
        self.generation_calls.append(kwargs)
        return {"success": True}

    def _log(self, message, level="INFO"):
        self.logs.append((level, message))

    def _get_current_task_id(self):
        return self.current_task_id

    def _read_chapter_content_from_disk(self, result, plan, chapter_num):
        return "合法自由写作正文"

    def _word_count_target_consume(self, _demand):
        return True


def _run(monkeypatch, task, feasibility=None):
    planner = _Planner(task, feasibility)
    monkeypatch.setattr(
        "core.freeform_task_planner.get_freeform_task_planner", lambda: planner,
    )
    monkeypatch.setattr(
        "core.ai_controller_demand_support._freeform_fetch_task_plan",
        lambda _self, _task_id: {"project_dir": "", "genre": "", "total_chapters": 1},
    )
    monkeypatch.setattr(
        "core.ai_controller_demand_support._freeform_apply_setting_constraints",
        lambda _self, prompt, _description, _state: (prompt, False),
    )
    controller = _Controller()
    result = AIDemandActionMixin._handle_freeform_writing(
        controller, "写一段续写", {"demand_type": "continuation"},
    )
    return result, planner, controller


def test_dataclass_task_is_read_without_dict_get(monkeypatch):
    task = FreeformTask(
        task_id="freeform-1",
        task_type=TaskType.CONTINUATION,
        original_demand="写一段续写",
        target_word_count=1800,
    )

    result, planner, _controller = _run(monkeypatch, task)

    assert result["action"] == "freeform_writing"
    assert result["content"] == "合法自由写作正文"
    assert "目标字数：1800" in result["explanation"]
    assert len(planner.results) == 1
    recorded = planner.results[0][1]
    assert recorded.task_id == "freeform-1"
    assert recorded.status == "completed"
    assert recorded.generated_content == "合法自由写作正文"
    assert recorded.actual_word_count == len("合法自由写作正文")
    assert recorded.errors == []


def test_infeasible_report_blocks_generation_with_issue(monkeypatch):
    task = FreeformTask(original_demand="", target_word_count=0)
    report = {"feasible": False, "issues": ["目标字数必须大于0", "用户需求不能为空"]}

    result, planner, controller = _run(monkeypatch, task, report)

    assert result["success"] is False
    assert "目标字数必须大于0" in result["explanation"]
    assert planner.results == []
    assert controller.generation_calls == []


def test_failed_generation_records_failed_task_result(monkeypatch):
    task = FreeformTask(task_id="freeform-fail", original_demand="写场景", target_word_count=500)
    planner = _Planner(task)
    monkeypatch.setattr(
        "core.freeform_task_planner.get_freeform_task_planner", lambda: planner,
    )
    monkeypatch.setattr(
        "core.ai_controller_demand_support._freeform_fetch_task_plan",
        lambda _self, _task_id: {},
    )
    controller = _Controller()
    controller.chapter_generator = SimpleNamespace(
        generate_chapter=lambda **_kwargs: {"success": False, "error": "生成器拒绝"},
    )

    result = AIDemandActionMixin._handle_freeform_writing(
        controller, "写场景", {"demand_type": "freeform_task"},
    )

    assert result["success"] is False
    recorded = planner.results[0][1]
    assert recorded.task_id == "freeform-fail"
    assert recorded.status == "failed"
    assert recorded.errors == ["生成器拒绝"]


def test_event_payload_with_task_dataclass_is_json_persistable():
    task = FreeformTask(task_id="event-task", task_type=TaskType.CONTINUATION)
    result = TaskResult(task_id=task.task_id, generated_content="正文")
    event = Event(event_type="freeform_task_completed", data={"task": task, "result": result})

    payload = event.to_dict()

    assert payload["data"]["task"]["task_type"] == "continuation"
    assert payload["data"]["result"]["generated_content"] == "正文"
    json.dumps(payload, ensure_ascii=False)
