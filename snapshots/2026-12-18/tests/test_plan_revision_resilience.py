"""坏 plan_revision 值韧性回归：非数字字符串/非空容器不得使 list/show 崩溃。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.writing_project_service import WritingProjectService


def _project_with_revision(root: Path, dirname: str, pid: str, bad_revision) -> Path:
    path = root / dirname
    (path / "system" / "task_plans").mkdir(parents=True)
    plan = {
        "task_id": "task-1", "project_id": pid, "title": "测试书",
        "status": "in_progress", "total_chapters": 40,
        "project_dir": str(path), "plan_revision": bad_revision,
    }
    (path / "system" / "task_plans" / "task-1.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8"
    )
    state = {"project_id": pid, "project_dir": str(path), "title": "测试书"}
    (path / "system" / "project_state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8"
    )
    return path


def test_task_planner_alignment_survives_bad_plan_revision():
    """GI-20261217-012434 回归面扩展：task_planner 修订比对不得被坏值炸掉。"""
    from core.task_planner import TaskPlanner

    plan = {"plan_revision": "abc", "total_chapters": 40, "total_word_count": 10000}
    manifest = {"revision": 3, "values": {"total_chapters": 42, "total_word_count": 12000}}
    TaskPlanner._align_plan_to_manifest(plan, manifest)  # 不得抛 ValueError
    assert plan["total_chapters"] == 42  # 坏值视为 0 ≠ 3 → 按 manifest 对齐


def test_bind_spec_plan_identity_survives_bad_plan_revision():
    """spec/plan 双侧坏修订号均不得炸项目 switch/绑定路径（GI-20261217-012434）。"""
    from core.project_creation_service import CreationApplicationService

    spec = {"plan_revision": "xyz"}
    plan = {"plan_revision": "abc"}
    CreationApplicationService._bind_spec_plan_identity(spec, plan)  # 不得抛 ValueError
    assert spec["plan_revision"] == 0
    spec2: dict = {}
    CreationApplicationService._bind_spec_plan_identity(spec2, {"plan_revision": [1, 2]})
    assert spec2["plan_revision"] == 0


def test_plan_manifest_refresh_survives_bad_projection_revision(tmp_path):
    from core.plan_manifest import PlanManifestStore

    store = PlanManifestStore(tmp_path)
    store.create(task_id="t1", values={"total_chapters": 40}, sources={})
    refreshed = store.refresh_projection({"plan_revision": "abc"})  # 不得抛 ValueError
    assert refreshed.get("needs_reload") is True  # 坏值视为 0 ≠ 1


@pytest.mark.parametrize(
    "bad_revision", ["abc", [1], {"x": 1}],
    ids=["non_numeric_str", "non_empty_list", "non_empty_dict"],
)
def test_bad_plan_revision_value_never_crashes_list_and_show(tmp_path, bad_revision):
    root = tmp_path / "novel_projects"
    path = _project_with_revision(root, "作品_pid-badrev", "pid-badrev", bad_revision)

    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    projects = service.list_projects(include_tests=False)
    item = next(p for p in projects if p.path == path.resolve())
    assert item.plan_revision == 0
    shown = service.get_project(project_dir=path)
    assert shown is not None
    assert shown.plan_revision == 0
