"""项目选择一致性回归（GI-e19d0c / GI-521629 / GI-3aff42）。

- 同 ID 冲突工程不得保存歧义默认 ID 后让 get_project 解析为空；
- 外部工程 switch 成功后，无参数 get_project 必须解析到所选目录工程；
- 总章数 plan/PSM 不一致时必须显式冲突标记，不得静默优先旧计划。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.writing_project_service import (
    ProjectPathError,
    WritingProjectService,
)


def _project(root: Path, dirname: str, *, pid: str, title: str = "测试书",
             task_id: str = "task-1", total_chapters: int = 0,
             state_total: int = 0) -> Path:
    path = root / dirname
    (path / "system" / "task_plans").mkdir(parents=True)
    plan: dict[str, object] = {
        "task_id": task_id, "project_id": pid, "title": title,
        "status": "in_progress", "project_dir": str(path),
    }
    if total_chapters:
        plan["total_chapters"] = total_chapters
    (path / "system" / "task_plans" / f"{task_id}.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8"
    )
    state: dict[str, object] = {"project_id": pid, "project_dir": str(path), "title": title}
    if state_total:
        state["total_chapters"] = state_total
    (path / "system" / "project_state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8"
    )
    return path


def test_switch_identity_conflict_rejects_ambiguous_id_without_saving(tmp_path):
    """GI-e19d0c：同 ID 工程 switch 必须拒绝，不得保存不可恢复的默认 ID。"""
    root = tmp_path / "novel_projects"
    outside = tmp_path / "outside"
    path_a = _project(root, "作品A_same", pid="same-id", title="书A")
    path_b = _project(outside, "作品B_same", pid="same-id", title="书B")

    service = WritingProjectService(
        projects_root=root, test_roots=[tmp_path / "test_output"],
        workspace_path=tmp_path / "workspace.json", registered_roots=[outside],
    )
    descriptor_a = service.get_project(project_dir=path_a)
    assert descriptor_a is not None

    with pytest.raises(ProjectPathError):
        service.switch(descriptor_a)

    workspace = service.load_workspace()
    assert workspace.get("last_formal_project_id") in ("", None)
    assert workspace.get("last_project_dir") in ("", None)
    # 两个工程数据均保留，禁止自动合并或改 ID
    assert path_b.is_dir()
    assert descriptor_a.project_id == "same-id"


def test_get_project_resolves_last_selected_external_dir(tmp_path):
    """GI-521629：外部工程 switch 成功后无参数 get_project 必须指向它，而非旧正式书。"""
    root = tmp_path / "novel_projects"
    outside = tmp_path / "outside"
    formal = _project(root, "都市_作品_pid-formal", pid="pid-formal", title="正式书")
    external = _project(outside, "external_作品_pid-external", pid="pid-external", title="外部书")

    service = WritingProjectService(
        projects_root=root, test_roots=[tmp_path / "test_output"],
        workspace_path=tmp_path / "workspace.json", registered_roots=[outside],
    )
    formal_desc = service.get_project(project_dir=formal)
    assert formal_desc is not None
    service.switch(formal_desc)
    external_desc = service.get_project(project_dir=external)
    assert external_desc is not None
    service.switch(external_desc)
    assert service.load_workspace().get("last_project_dir") == str(external.resolve())

    fresh = WritingProjectService(
        projects_root=root, test_roots=[tmp_path / "test_output"],
        workspace_path=tmp_path / "workspace.json", registered_roots=[outside],
    )
    selected = fresh.get_project()
    assert selected is not None
    assert selected.project_id == "pid-external"
    assert selected.path == external.resolve()


def test_chapters_total_conflict_flagged_not_silently_preferring_plan(tmp_path):
    """GI-3aff42：plan 与 PSM 总章数不一致必须标记冲突，不得静默优先旧计划。"""
    root = tmp_path / "novel_projects"
    path = _project(root, "都市_作品_pid-c", pid="pid-c",
                    total_chapters=100, state_total=20)
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")

    item = service.get_project(project_dir=path)
    assert item is not None
    assert item.chapters_conflict is True
    assert item.chapters_total == 20
    payload = item.to_dict()
    assert payload["chapters_conflict"] is True


def test_chapters_total_no_conflict_when_sources_agree_or_single(tmp_path):
    """GI-3aff42：口径一致或单一来源时不误报冲突，保持原取值语义。"""
    root = tmp_path / "novel_projects"
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")

    agree = _project(root, "都市_作品_pid-d", pid="pid-d",
                     total_chapters=30, state_total=30)
    item2 = service.get_project(project_dir=agree)
    assert item2 is not None
    assert item2.chapters_conflict is False
    assert item2.chapters_total == 30

    only_plan = _project(root, "都市_作品_pid-e", pid="pid-e", total_chapters=30)
    item3 = service.get_project(project_dir=only_plan)
    assert item3 is not None
    assert item3.chapters_conflict is False
    assert item3.chapters_total == 30
