"""写作中心项目注册、工作区与受控路径服务契约。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.writing_project_service import (
    ProjectPathError,
    WritingProjectService,
    repair_candidates,
    resolve_resource,
)


def _project(root: Path, dirname: str, *, pid: str, title: str = "测试书",
             task_id: str = "task-1", status: str = "in_progress") -> Path:
    path = root / dirname
    (path / "system" / "task_plans").mkdir(parents=True)
    plan = {
        "task_id": task_id, "project_id": pid, "title": title,
        "status": status, "total_chapters": 40,
        "project_dir": str(path),
    }
    (path / "system" / "task_plans" / f"{task_id}.json").write_text(
        json.dumps(plan, ensure_ascii=False), encoding="utf-8"
    )
    state = {"project_id": pid, "project_dir": str(path), "title": title}
    (path / "system" / "project_state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8"
    )
    return path


def test_scan_classifies_formal_test_external_and_broken(tmp_path):
    root = tmp_path / "novel_projects"
    formal = _project(root, "都市_作品_pid-a", pid="pid-a", title="正式书")
    test_root = tmp_path / "test_output"
    smoke = _project(test_root, "smoke_ux", pid="smoke-id", title="冒烟书")
    broken = root / "broken"
    (broken / "system").mkdir(parents=True)
    (broken / "system" / "project_state.json").write_text("{bad", encoding="utf-8")
    (test_root / "not-a-project").mkdir(parents=True)
    (test_root / "unrelated.txt").write_text("not a directory project", encoding="utf-8")

    service = WritingProjectService(
        projects_root=root, test_roots=[test_root],
        workspace_path=tmp_path / "workspace.json",
    )
    projects = service.list_projects(include_tests=False)
    by_id = {item.project_id: item for item in projects if item.project_id}
    assert "pid-a" in by_id
    assert by_id["pid-a"].origin == "formal"
    assert by_id["pid-a"].name == "正式书"
    assert by_id["pid-a"].task_id == "task-1"
    assert by_id["pid-a"].plan_revision == 0
    assert "smoke-id" not in by_id
    assert any(item.path == broken.resolve() and item.path_status == "broken_json"
               for item in projects)
    all_projects = service.list_projects(include_tests=True)
    assert all(item.path.name != "not-a-project" for item in all_projects)
    smoke_item = next(item for item in all_projects if item.path == smoke.resolve())
    assert smoke_item.origin == "test"
    assert smoke_item.recoverable_runs == []
    assert formal in [item.path for item in all_projects]


def test_project_list_exposes_terminal_book_run_without_rewriting_plan(tmp_path):
    root = tmp_path / "novel_projects"
    path = _project(root, "作品_pid-run", pid="pid-run", status="outline_generated")
    runs = path / "system" / "book_runs"
    runs.mkdir(parents=True)
    (runs / "run-done.json").write_text(json.dumps({
        "run_id": "run-done",
        "status": "completed",
        "delivery_status": "complete_with_secondary",
        "updated_at": "2026-12-12T20:00:00",
        "finalization": {"status": "done", "replay_required": False},
    }, ensure_ascii=False), encoding="utf-8")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")

    item = next(item for item in service.list_projects() if item.project_id == "pid-run")
    payload = item.to_dict()

    assert item.task_status == "outline_generated"
    assert payload["plan_task_status"] == "outline_generated"
    assert payload["run_status"] == "completed"
    assert payload["delivery_status"] == "complete_with_secondary"
    assert payload["display_task_status"] == "delivery_review"


def test_active_run_does_not_inherit_old_completed_delivery(tmp_path):
    root = tmp_path / "novel_projects"
    path = _project(root, "作品_pid-active", pid="pid-active", status="in_progress")
    runs = path / "system" / "book_runs"
    runs.mkdir(parents=True)
    (runs / "run-old.json").write_text(json.dumps({
        "run_id": "run-old", "status": "completed",
        "delivery_status": "complete_with_secondary",
        "updated_at": "2026-12-12T20:00:00", "finalization": {"status": "done"},
    }), encoding="utf-8")
    (runs / "run-active.json").write_text(json.dumps({
        "run_id": "run-active", "status": "running", "updated_at": "2026-12-13T01:00:00",
    }), encoding="utf-8")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")

    item = next(item for item in service.list_projects() if item.project_id == "pid-active")

    assert item.has_active_run is True
    assert item.run_status == "running"
    assert item.display_task_status == ""
    assert item.task_status == "in_progress"


def test_archived_nested_project_is_classified_archived(tmp_path):
    root = tmp_path / "novel_projects"
    archived = _project(root / "99_归档" / "2026", "旧作_pid-old", pid="pid-old")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    item = next(item for item in service.list_projects() if item.path == archived.resolve())
    assert item.origin == "archived"




def test_switch_persists_selection_for_next_cli_process(tmp_path):
    root = tmp_path / "novel_projects"
    path = _project(root, "作品_pid-switch", pid="pid-switch", task_id="task-switch")
    workspace = tmp_path / "data" / "runtime" / "writing_workspace.json"
    service = WritingProjectService(root, workspace_path=workspace)
    project = service.get_project(project_dir=path)

    service.switch(project)
    restored = WritingProjectService(root, workspace_path=workspace)

    assert restored.get_project().project_id == "pid-switch"
    assert restored.load_workspace()["last_task_id"] == "task-switch"


def test_default_project_never_auto_selects_test_without_formal_choice(tmp_path):
    root = tmp_path / "novel_projects"
    test_root = tmp_path / "test_output"
    _project(test_root, "smoke_ux", pid="smoke-id")
    service = WritingProjectService(
        root, test_roots=[test_root], workspace_path=tmp_path / "workspace.json",
    )
    smoke = service.get_project(project_id="smoke-id")
    assert smoke is not None and smoke.origin == "test"
    service.remember_selection("smoke-id", smoke.path, origin="test")
    restored = WritingProjectService(
        root, test_roots=[test_root], workspace_path=tmp_path / "workspace.json",
    )
    assert restored.get_project() is None


def test_missing_path_candidates_unique_and_ambiguous(tmp_path):
    root = tmp_path / "novel_projects"
    one = _project(root, "都市_作品_pid-old", pid="pid-old")
    plan = {"project_id": "pid-old", "project_dir": "C:\ExampleProject\\novel_projects\\old"}
    candidates = repair_candidates(plan, projects_root=root)
    assert [item.path for item in candidates] == [one.resolve()]
    assert candidates[0].match_reason

    _project(root, "历史_作品_pid-old", pid="pid-old", task_id="task-2")
    ambiguous = repair_candidates(plan, projects_root=root)
    assert len(ambiguous) == 2
    assert candidates[0].path != ambiguous[0].path or len(ambiguous) == 2


def test_repair_requires_confirmation_and_backup(tmp_path):
    root = tmp_path / "novel_projects"
    project = _project(root, "作品_pid-a", pid="pid-a")
    plan_path = project / "system" / "task_plans" / "task-1.json"
    original = json.loads(plan_path.read_text(encoding="utf-8"))
    original["project_dir"] = "D:\\missing\\old"
    plan_path.write_text(json.dumps(original), encoding="utf-8")
    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    descriptor = service.get_project(project_dir=project)
    assert descriptor.path_status == "stale_project_dir"
    assert descriptor.stale_project_dir == original["project_dir"]
    assert descriptor.plan_path == str(plan_path.resolve())
    assert any(item["path"] == str(project.resolve()) for item in descriptor.repair_candidates)
    before = plan_path.read_bytes()
    preview = service.plan_path_repair(
        task_id="task-1", stale_project_dir=original["project_dir"],
        project_id="pid-a", selected_dir=project,
    )
    assert preview["requires_confirmation"] is True
    assert plan_path.read_bytes() == before

    result = service.apply_path_repair(preview, confirmed=False)
    assert result["status"] == "confirmation_required"
    assert plan_path.read_bytes() == before

    result = service.apply_path_repair(preview, confirmed=True)
    assert result["status"] == "applied"
    assert json.loads(plan_path.read_text(encoding="utf-8"))["project_dir"] == str(project.resolve())
    assert Path(result["backup"]).is_file()
    assert json.loads(Path(result["backup"]).read_text(encoding="utf-8"))["project_dir"] == "D:\\missing\\old"


def test_manual_external_project_and_duplicate_identity_conflict(tmp_path):
    root = tmp_path / "novel_projects"
    external = _project(tmp_path / "manually-added", "my-book", pid="external-1")
    service = WritingProjectService(
        root, workspace_path=tmp_path / "workspace.json",
        registered_roots=[external],
    )
    item = next(item for item in service.list_projects() if item.path == external.resolve())
    assert item.origin == "external"

    second = _project(root, "另一个_pid-a", pid="pid-a")
    first = _project(root, "作品_pid-a", pid="pid-a")
    projects = service.list_projects()
    duplicates = [item for item in projects if item.project_id == "pid-a"]
    assert len(duplicates) == 2
    assert all(item.identity_conflict for item in duplicates)
    assert first != second


def test_migrate_global_plans_records_report_in_workspace(tmp_path):
    root = tmp_path / "novel_projects"
    project = _project(root, "作品_pid-a", pid="pid-a", task_id="task-a")
    global_plans = tmp_path / "global_plans"
    global_plans.mkdir()
    source = global_plans / "legacy-task.json"
    source.write_text(json.dumps({
        "task_id": "legacy-task", "project_id": "pid-a", "project_dir": str(project),
        "status": "in_progress",
    }, ensure_ascii=False), encoding="utf-8")
    workspace = tmp_path / "workspace.json"
    service = WritingProjectService(
        root, workspace_path=workspace, test_roots=[tmp_path / "test_output"],
        global_plans_dir=global_plans,
    )
    report = service.migrate_global_plans()
    assert report["summary"]["copied"] == 1
    saved = service.load_workspace()
    assert saved["migration_report_path"].endswith("writing_plan_migration.json")
    assert Path(saved["migration_report_path"]).is_file()
    assert saved["migration_summary"]["copied"] == 1
    assert source.is_file()

    second = service.migrate_global_plans()
    assert second["summary"]["copied"] == 0
    assert second["summary"]["already_exists"] == 1


def test_controlled_resource_open_rejects_traversal_and_executables(tmp_path):
    project = _project(tmp_path / "novel_projects", "作品_pid-a", pid="pid-a")
    body = project / "04_正文" / "第001章.md"
    body.parent.mkdir(parents=True)
    body.write_text("正文", encoding="utf-8")
    allowed_root = project.resolve()
    resolved = resolve_resource(body, allowed_roots=[allowed_root], allowed_suffixes={".md", ".txt", ".json"})
    assert resolved == body.resolve()

    with pytest.raises(ProjectPathError):
        resolve_resource(project / ".." / "secret.txt", allowed_roots=[allowed_root])
    exe = project / "report.exe"
    exe.write_bytes(b"MZ")
    with pytest.raises(ProjectPathError):
        resolve_resource(exe, allowed_roots=[allowed_root])
    outside = tmp_path / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    with pytest.raises(ProjectPathError):
        resolve_resource(outside, allowed_roots=[allowed_root])

    # 用户显式选择的外部文件必须通过独立 allowed_root 授权，而非静默放行。
    assert resolve_resource(outside, allowed_roots=[outside.parent]) == outside.resolve()


@pytest.mark.parametrize(
    "raw", ["{bad", "[]", "null", '"just-text"'], ids=["broken", "root_list", "root_null", "root_text"],
)
def test_unreadable_plan_reports_broken_json_path_status(tmp_path, raw):
    root = tmp_path / "novel_projects"
    path = _project(root, "作品_pid-plan", pid="pid-plan")
    (path / "system" / "task_plans" / "task-1.json").write_text(raw, encoding="utf-8")

    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    projects = service.list_projects(include_tests=False)
    item = next(p for p in projects if p.path == path.resolve())

    assert item.path_status == "broken_json", (item.path_status, item.task_status)


def test_readable_plan_keeps_ok_path_status(tmp_path):
    root = tmp_path / "novel_projects"
    path = _project(root, "作品_pid-ok", pid="pid-ok")

    service = WritingProjectService(root, workspace_path=tmp_path / "workspace.json")
    item = service.get_project(project_dir=path)

    assert item is not None
    assert item.path_status == "ok"
