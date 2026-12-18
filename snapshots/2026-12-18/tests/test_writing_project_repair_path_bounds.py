"""任务计划路径修复的目录边界约束（GI-20261217-014330-654a9b）。

预览与应用两端都必须把计划文件限制在所选工程 system/task_plans 内，
且 task_id 必须是安全的计划文件名；禁止改写工程外 JSON。
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.writing_project_service import (
    ProjectPathError,
    WritingProjectService,
)


def _project(root: Path, dirname: str, *, pid: str, task_id: str = "task-1") -> Path:
    path = root / dirname
    (path / "system" / "task_plans").mkdir(parents=True)
    plan = {
        "task_id": task_id, "project_id": pid, "title": "测试书",
        "status": "in_progress", "total_chapters": 40,
        "project_dir": str(path),
    }
    (path / "system" / "task_plans" / f"{task_id}.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8"
    )
    state = {"project_id": pid, "project_dir": str(path), "title": "测试书"}
    (path / "system" / "project_state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8"
    )
    return path


def _victim_plan(path: Path, task_id: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "task_id": task_id, "project_id": "pid-out", "title": "外部计划",
        "status": "in_progress", "project_dir": "D:\\outside\\before",
    }, ensure_ascii=False), encoding="utf-8")
    return path


def test_plan_path_repair_rejects_traversal_task_id(tmp_path):
    root = tmp_path / "novel_projects"
    project = _project(root, "作品_pid-a", pid="pid-a")
    victim = _victim_plan(tmp_path / "outside_task_by_id.json", "..\\..\\..\\..\\outside_task_by_id")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    before = victim.read_bytes()
    for evil in (
        "..\\..\\..\\..\\outside_task_by_id",
        "../../../../outside_task_by_id",
        "sub/task-1",
    ):
        with pytest.raises(ProjectPathError):
            service.plan_path_repair(
                task_id=evil, stale_project_dir="D:\\outside\\before",
                project_id="pid-a", selected_dir=project,
            )
    assert victim.read_bytes() == before


def test_plan_path_repair_rejects_out_of_project_plan_path(tmp_path):
    root = tmp_path / "novel_projects"
    project = _project(root, "作品_pid-a", pid="pid-a")
    outside = _victim_plan(tmp_path / "outside" / "task-1.json", "task-1")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    before = outside.read_bytes()
    with pytest.raises(ProjectPathError):
        service.plan_path_repair(
            task_id="task-1", stale_project_dir="D:\\outside\\before",
            project_id="pid-a", selected_dir=project, plan_path=outside,
        )
    assert outside.read_bytes() == before


def test_apply_path_repair_rejects_forged_preview_outside_target(tmp_path):
    root = tmp_path / "novel_projects"
    project = _project(root, "作品_pid-a", pid="pid-a")
    outside = _victim_plan(tmp_path / "outside" / "task-1.json", "task-1")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    before = outside.read_bytes()
    digest = hashlib.sha256(before).hexdigest()
    forged = {
        "status": "preview",
        "requires_confirmation": True,
        "task_id": "task-1",
        "project_id": "pid-a",
        "plan_path": str(outside),
        "stale_project_dir": "D:\\outside\\before",
        "selected_dir": str(project),
        "original_sha256": digest,
    }
    with pytest.raises(ProjectPathError):
        service.apply_path_repair(forged, confirmed=True)
    assert outside.read_bytes() == before
    assert not (outside.parent / "system").exists()
