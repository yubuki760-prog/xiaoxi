"""Task 3：TaskPlanner 项目重绑定与旧计划可回滚迁移契约。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from core.task_planner import TaskPlanner
from core.writing_plan_migration import PlanMigrationService


def _plan(task_id: str, pid: str, project_dir: Path, **extra) -> dict:
    data = {
        "task_id": task_id, "project_id": pid, "project_dir": str(project_dir),
        "title": task_id, "status": "in_progress", "updated_at": "2026-12-05T18:00:00",
    }
    data.update(extra)
    return data


def _write(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _project(root: Path, dirname: str, pid: str) -> Path:
    path = root / dirname
    (path / "system").mkdir(parents=True, exist_ok=True)
    (path / "04_正文").mkdir(parents=True, exist_ok=True)
    (path / "system" / "project_state.json").write_text(
        json.dumps({"project_id": pid, "project_dir": str(path)}), encoding="utf-8"
    )
    return path


def _assert_project_tasks(planner, project_id, task_id, foreign_id):
    task = planner.get_task_by_project(project_id)
    assert task is not None
    assert task["task_id"] == task_id
    assert planner.get_active_task_id() == task_id
    assert [item["task_id"] for item in planner.list_all_tasks()] == [task_id]
    assert planner.get_plan(foreign_id) == {}


def test_bind_project_is_idempotent_and_isolates_active_tasks(tmp_path):
    a = tmp_path / "project-a"
    b = tmp_path / "project-b"
    planner = TaskPlanner(project_dir=str(a))
    _write(a / "system" / "task_plans" / "task-a.json", _plan("task-a", "a", a))
    _write(b / "system" / "task_plans" / "task-b.json", _plan("task-b", "b", b))

    planner.bind_project(str(b))
    assert Path(planner.project_dir) == b.resolve()
    assert Path(planner.plans_dir) == b.resolve() / "system" / "task_plans"
    _assert_project_tasks(planner, "b", "task-b", "task-a")

    planner.bind_project(str(b))
    assert planner.get_active_task_id() == "task-b"
    planner.bind_project(str(a))
    _assert_project_tasks(planner, "a", "task-a", "task-b")


def test_get_active_task_id_explicit_project_rejects_foreign_plan(tmp_path):
    root = tmp_path / "a"
    planner = TaskPlanner(project_dir=str(root))
    _write(root / "system" / "task_plans" / "task-a.json", _plan("task-a", "a", root))
    foreign = _plan("task-smoke", "smoke", tmp_path / "smoke")
    foreign["updated_at"] = "2026-12-05T20:00:00"
    _write(root / "system" / "task_plans" / "task-smoke.json", foreign)
    assert planner.get_active_task_id(project_id="a") == "task-a"
    assert planner.get_active_task_id() == "task-smoke"


def test_migration_copies_unique_plans_preserves_sources_and_is_idempotent(tmp_path):
    projects_root = tmp_path / "novel_projects"
    a = _project(projects_root, "都市_作品_pid-a", "pid-a")
    b = _project(projects_root, "作品_pid-b", "pid-b")
    global_plans = tmp_path / "global" / "plans"
    source_a = _write(global_plans / "task-a.json", _plan("task-a", "pid-a", a))
    source_b = _write(global_plans / "task-b.json", _plan("task-b", "pid-b", b))
    service = PlanMigrationService(
        global_plans_dir=global_plans, projects_root=projects_root,
        report_path=tmp_path / "migration" / "report.json",
        backup_root=tmp_path / "migration-backup",
    )
    report = service.migrate_all()
    assert report["summary"]["copied"] == 2
    assert report["summary"]["pending_assignment"] == 0
    for source, project in ((source_a, a), (source_b, b)):
        target = project / "system" / "task_plans" / source.name
        assert target.is_file()
        assert hashlib.sha256(target.read_bytes()).digest() == hashlib.sha256(source.read_bytes()).digest()
        assert source.is_file(), "原全局计划必须保留"
    second = service.migrate_all()
    assert second["summary"]["copied"] == 0
    assert second["summary"]["already_exists"] == 2
    assert second["summary"]["conflicts"] == 0


def _write_conflict_fixtures(global_plans, a1, test_project, tmp_path):
    _write(global_plans / "task-a.json", _plan("task-a", "pid-a", a1))
    _write(global_plans / "task-conflict.json", _plan("task-conflict", "pid-c", a1))
    _write(global_plans / "task-test.json", _plan("task-test", "smoke", test_project))
    unknown = _plan("task-unknown", "missing", tmp_path / "D" / "missing")
    unknown["project_dir"] = "C:\ExampleProject\\missing"
    _write(global_plans / "task-unknown.json", unknown)


def _assert_conflict_summary(report):
    summary = report["summary"]
    expected = {"conflicts": 1, "pending_assignment": 2, "test_plans": 1}
    assert {key: summary[key] for key in expected} == expected
    pending_a = next(item for item in report["items"] if item["task_id"] == "task-a")
    assert pending_a["reason"] == "multiple_project_candidates"
    statuses = {item["status"] for item in report["items"]}
    assert {"conflict", "pending_assignment"} <= statuses


def _assert_conflict_artifacts(report, target, test_project):
    local_plan = json.loads(target.read_text(encoding="utf-8"))
    assert local_plan["title"] == "本地更新版本"
    assert local_plan["plan_revision"] == 9
    assert (test_project / "system" / "task_plans" / "task-test.json").is_file()


def _assert_conflict_report(report, target, test_project):
    _assert_conflict_summary(report)
    _assert_conflict_artifacts(report, target, test_project)


def test_migration_conflicts_ambiguous_unknown_and_test_classification(tmp_path):
    projects_root = tmp_path / "novel_projects"
    a1 = _project(projects_root, "作品_pid-a", "pid-a")
    _project(projects_root, "历史_pid-a", "pid-a")
    (a1 / "system" / "project_state.json").write_text(
        json.dumps({"project_id": "pid-c", "project_dir": str(a1)}), encoding="utf-8"
    )
    test_project = _project(tmp_path / "test_output", "smoke", "smoke")
    global_plans = tmp_path / "global"
    _write_conflict_fixtures(global_plans, a1, test_project, tmp_path)

    target = a1 / "system" / "task_plans" / "task-conflict.json"
    _write(target, _plan("task-conflict", "pid-c", a1, title="本地更新版本", plan_revision=9))
    service = PlanMigrationService(
        global_plans_dir=global_plans, projects_root=projects_root,
        test_roots=[tmp_path / "test_output"],
        report_path=tmp_path / "report.json", backup_root=tmp_path / "backup",
    )
    report = service.migrate_all()
    assert report["summary"]["conflicts"] == 1
    assert report["summary"]["pending_assignment"] == 2
    assert report["summary"]["test_plans"] == 1
    assert json.loads(target.read_text(encoding="utf-8"))["plan_revision"] == 9
    _assert_conflict_report(report, target, test_project)


def test_one_plan_copy_failure_does_not_block_remaining_plans(tmp_path, monkeypatch):
    projects_root = tmp_path / "novel_projects"
    a = _project(projects_root, "作品_pid-a", "pid-a")
    b = _project(projects_root, "作品_pid-b", "pid-b")
    global_plans = tmp_path / "global"
    _write(global_plans / "task-a.json", _plan("task-a", "pid-a", a))
    source_b = _write(global_plans / "task-b.json", _plan("task-b", "pid-b", b))
    service = PlanMigrationService(
        global_plans_dir=global_plans, projects_root=projects_root,
        report_path=tmp_path / "report.json", backup_root=tmp_path / "backup",
    )
    original_copy = __import__("shutil").copy2

    def fail_for_a(source, target):
        if Path(source).name == "task-a.json":
            error = "disk full"
            raise OSError(error)
        return original_copy(source, target)

    monkeypatch.setattr("core.writing_plan_migration.shutil.copy2", fail_for_a)
    report = service.migrate_all()

    assert report["summary"]["failed"] == 1
    assert report["summary"]["copied"] == 1
    assert (b / "system" / "task_plans" / "task-b.json").is_file()
    assert source_b.is_file()
    failure = next(item for item in report["items"] if item["status"] == "failed")
    assert failure["task_id"] == "task-a"
    assert failure["error_type"] == "OSError"
    assert "disk full" in failure["error"]


def test_migration_same_content_is_existing_and_corrupt_plan_does_not_block(tmp_path):
    root = tmp_path / "novel_projects"
    a = root / "作品_pid-a"
    source = _write(tmp_path / "global" / "task-a.json", _plan("task-a", "pid-a", a))
    target = a / "system" / "task_plans" / "task-a.json"
    _write(target, json.loads(source.read_text(encoding="utf-8")))
    corrupt = tmp_path / "global" / "broken.json"
    corrupt.write_text("{bad", encoding="utf-8")
    service = PlanMigrationService(
        global_plans_dir=tmp_path / "global", projects_root=root,
        report_path=tmp_path / "report.json", backup_root=tmp_path / "backup",
    )
    report = service.migrate_all()
    assert report["summary"]["already_exists"] == 1
    assert report["summary"]["invalid"] == 1
    assert corrupt.is_file()
