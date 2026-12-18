"""Task lookup must bind only exact project ownership, never ID prefixes."""

from __future__ import annotations

from types import SimpleNamespace

from core.ai_controller_runtime_support import (
    _active_task_by_project_scan,
    _reverse_lookup_task_id,
)


class Planner:
    def __init__(self, tasks) -> None:
        self.tasks = tasks

    def list_all_tasks(self):
        return self.tasks

    def get_active_task_id(self, project_id=None):
        assert project_id == "project-a"
        if any(isinstance(task, dict) and task.get("project_id") == project_id for task in self.tasks):
            return "exact-active"
        return ""


def test_active_task_prefers_planner_project_filtered_api() -> None:
    controller = SimpleNamespace(task_planner=Planner([
        {"task_id": "exact-task", "project_id": "project-a"},
        {"task_id": "wrong-prefix", "project_id": "project-ab"},
    ]))

    assert _active_task_by_project_scan(controller, "project-a") == "exact-active"


def test_scan_does_not_match_project_id_prefix_or_non_mapping() -> None:
    controller = SimpleNamespace(task_planner=Planner([
        {"task_id": "project-a-other", "project_id": "project-ab"},
        object(),
    ]))

    assert _active_task_by_project_scan(controller, "project-a") is None


def test_reverse_lookup_skips_non_mapping_and_requires_exact_project() -> None:
    planner = Planner([
        object(),
        {"task_id": "wrong", "project_id": "project-ab"},
        {"task_id": "right", "project_id": "project-a"},
    ])

    assert _reverse_lookup_task_id(planner, "project-a") == "right"
