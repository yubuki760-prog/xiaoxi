from __future__ import annotations

from core.ai_controller_intent_support import _state_ctx_plan_by_project


class _Planner:
    def __init__(self, tasks):
        self.tasks = tasks

    def list_all_tasks(self):
        return list(self.tasks)


class _Host:
    def __init__(self, tasks):
        self.task_planner = _Planner(tasks)
        self.logs = []

    def _log(self, message, level="INFO"):
        self.logs.append((level, message))


def test_project_lookup_uses_newest_task_first_and_skips_other_projects():
    tasks = [
        {"task_id": "newest", "project_id": "p1", "updated_at": "2026-12-14T10:00:00"},
        {"task_id": "other", "project_id": "p2", "updated_at": "2026-12-13T10:00:00"},
        {"task_id": "oldest", "project_id": "p1", "updated_at": "2026-12-12T10:00:00"},
    ]
    host = _Host(tasks)

    plan = _state_ctx_plan_by_project(host, None, "p1")

    assert plan["task_id"] == "newest"


def test_existing_explicit_task_plan_is_not_replaced_by_project_lookup():
    explicit = {"task_id": "explicit", "project_id": "p1"}
    host = _Host([{"task_id": "newest", "project_id": "p1"}])

    plan = _state_ctx_plan_by_project(host, explicit, "p1")

    assert plan is explicit


def test_malformed_task_rows_do_not_abort_project_lookup():
    host = _Host(["bad", {"task_id": "valid", "project_id": "p1"}])

    plan = _state_ctx_plan_by_project(host, None, "p1")

    assert plan == {"task_id": "valid", "project_id": "p1"}
