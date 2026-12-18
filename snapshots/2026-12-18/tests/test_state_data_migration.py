"""Task 8：状态/计划/spec 旧样本迁移、损坏隔离与写失败恢复契约。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from core import project_state_manager as psm_module
from core.project_state_manager import (
    ProjectStateManager,
    ProjectStatus,
    TransitionCommand,
)
from core.task_planner import TaskPlanner


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def env(tmp_path, monkeypatch):
    ProjectStateManager.reset_instance_for_test()
    legacy_dir = tmp_path / "legacy"
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", legacy_dir)
    manager = ProjectStateManager()
    manager.initialize()
    monkeypatch.setattr(manager, "_sync_to_state_bus_locked", lambda: None)
    project_dir = tmp_path / "novel_projects" / "p-old"
    (project_dir / "system").mkdir(parents=True)
    manager._state.project_dir = str(project_dir)
    yield SimpleNamespace(manager=manager, project_dir=project_dir, tmp_path=tmp_path)
    ProjectStateManager.reset_instance_for_test()


def _state_path(project_dir: Path) -> Path:
    return project_dir / "system" / "project_state.json"


def _write_state(project_dir: Path, data: Any) -> Path:
    path = _state_path(project_dir)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def _v0_state() -> dict[str, Any]:
    return {
        "project_id": "p-old",
        "task_id": "t-old",
        "project_dir": "",
        "status": "writing",
        "outline_exists": True,
        "outline_confirmed": True,
        "creation_allowed": True,
        "title": "旧书",
        "unknown_legacy_field": {"keep": True},
    }


def _assert_v0_state_migrated(state) -> None:
    assert state.status is ProjectStatus.IN_PROGRESS
    assert state.schema_version == 1
    assert state.creation_allowed is True
    assert state._extensions["unknown_fields"]["unknown_legacy_field"] == {"keep": True}
    assert state._extensions["access_grants"][0]["source"] == "unknown_legacy"


def _assert_migration_backup(report: dict[str, Any], original_hash: str) -> Path:
    assert report["status"] == "MIGRATED"
    assert report["source_sha256"] == original_hash
    backup = Path(report["backup_path"])
    assert backup.is_file()
    assert _sha(backup) == original_hash
    return backup


def test_psm_v0_migration_is_idempotent_preserves_unknown_and_body(env):
    body = env.project_dir / "04_正文" / "第001章.txt"
    body.parent.mkdir(parents=True)
    body.write_text("用户正文，不得改动。", encoding="utf-8")
    body_hash = _sha(body)
    source = _v0_state()
    path = _write_state(env.project_dir, source)
    original_hash = _sha(path)

    assert env.manager.load_state("p-old") is True
    state = env.manager.snapshot()
    _assert_v0_state_migrated(state)
    first_revision = state.revision
    migrated_bytes = path.read_bytes()
    report = env.manager.get_recovery_report()
    _assert_migration_backup(report, original_hash)

    assert env.manager.load_state("p-old") is True
    assert path.read_bytes() == migrated_bytes
    assert env.manager.snapshot().revision == first_revision
    assert len(list((env.project_dir / "system" / "backups" / "migrations").rglob("*.bak"))) == 1
    assert _sha(body) == body_hash


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda data: data.update(status="teleporting"), "UNKNOWN_STATUS"),
        (lambda data: data.update(schema_version=99), "UNSUPPORTED_SCHEMA"),
        (lambda data: data.update(project_id="other-project"), "PROJECT_ID_MISMATCH"),
    ],
)
def test_psm_invalid_identity_status_or_version_blocks_without_overwrite(env, mutate, code):
    data = _v0_state()
    data["status"] = "in_progress"
    mutate(data)
    path = _write_state(env.project_dir, data)
    original = path.read_bytes()

    assert env.manager.load_state("p-old") is False
    report = env.manager.get_recovery_report()
    assert report["code"] == code
    assert report["original_preserved"] is True
    assert report["recovery_options"]
    assert path.read_bytes() == original
    assert env.manager.recovery_required is True

    before_write_attempt = env.manager.snapshot()
    result = env.manager.transition(TransitionCommand(
        target_status=ProjectStatus.PLANNING, source="test"
    ))
    assert result.code == "RECOVERY_REQUIRED"
    assert path.read_bytes() == original
    env.manager.set_creation_allowed(True, source="test_blocked")
    env.manager.set_progress(total_chapters=99, source="test_blocked")
    assert env.manager.snapshot() == before_write_attempt


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("completed_chapters", {"bad": 1}),
        ("total_chapters", "很多"),
        ("revision", "abc"),
        ("completed_chapters", -10),
        ("current_chapter", -5),
        ("completed_chapters", True),
        ("applied_command_ids", "cmd-1"),
        ("_extensions", []),
        ("status_history", {"bad": 1}),
        ("title", {"bad": 1}),
        ("project_id", ["p-old"]),
        ("project_dir", ["/tmp/x"]),
        ("last_command_id", ["cmd"]),
        ("created_at", []),
        ("status_updated_at", {}),
    ],
)
def test_dirty_state_field_types_fail_closed_without_overwrite(env, field, bad_value):
    data = _v0_state()
    data.update({"schema_version": 1, "status": "in_progress", field: bad_value})
    path = _write_state(env.project_dir, data)
    original = path.read_bytes()

    assert env.manager.load_state("p-old") is False
    report = env.manager.get_recovery_report()
    assert report["code"] == "CORRUPT_STATE"
    assert field in report["message"]
    assert report["original_preserved"] is True
    assert report["recovery_required"] is True
    assert path.read_bytes() == original
    assert env.manager.snapshot().completed_chapters == 0

    before = env.manager.snapshot()
    env.manager.set_progress(total_chapters=99, source="test_blocked")
    assert env.manager.snapshot() == before
    assert path.read_bytes() == original


def test_progress_exceeding_total_chapters_fails_closed(env):
    data = _v0_state()
    data.update({
        "schema_version": 1, "status": "in_progress",
        "total_chapters": 3, "completed_chapters": 9, "current_chapter": 9,
    })
    path = _write_state(env.project_dir, data)
    original = path.read_bytes()

    assert env.manager.load_state("p-old") is False
    report = env.manager.get_recovery_report()
    assert report["code"] == "CORRUPT_STATE"
    assert "total_chapters" in report["message"]
    assert report["original_preserved"] is True
    assert path.read_bytes() == original


@pytest.mark.parametrize("root", [[], "bad-root", 42])
def test_non_object_state_root_is_blocked_without_attribute_error(env, root):
    path = _write_state(env.project_dir, root)
    original = path.read_bytes()
    assert env.manager.load_state("p-old") is False
    assert env.manager.get_recovery_report()["code"] == "CORRUPT_STATE"
    assert path.read_bytes() == original


def test_corrupt_psm_is_quarantined_and_startup_cannot_derive_from_plan(env):
    path = _state_path(env.project_dir)
    path.write_text('{"project_id":"p-old","status":', encoding="utf-8")
    original = path.read_bytes()

    assert env.manager.load_state("p-old") is False
    report = env.manager.get_recovery_report()
    assert report["code"] == "JSON_CORRUPT"
    quarantine = Path(report["quarantine_path"])
    assert quarantine.is_file()
    assert quarantine.read_bytes() == original
    assert path.read_bytes() == original

    from core.ai_controller import AIController

    host: Any = SimpleNamespace(
        project_state=env.manager,
        _log=lambda msg, level="INFO": None,
    )
    AIController._psm_apply_active_task(host, {
        "task_id": "t-from-plan", "project_id": "p-old", "status": "in_progress",
    })
    assert env.manager.snapshot().task_id == ""
    assert env.manager.snapshot().status is ProjectStatus.NONE


def test_outline_confirmation_conflict_requires_review_not_automatic_write(env):
    data = _v0_state()
    data.update(status="in_progress", outline_confirmed=False, creation_allowed=True)
    _write_state(env.project_dir, data)

    assert env.manager.load_state("p-old") is True
    report = env.manager.get_recovery_report()
    assert report["status"] == "REVIEW_REQUIRED"
    assert report["review_reasons"] == ["OUTLINE_CONFIRMATION_CONFLICT"]
    assert env.manager.is_ready_for_writing() is False
    assert env.manager.snapshot().creation_allowed is False

    healed = env.manager.self_heal()
    assert healed["fixes_applied"] == 0
    assert env.manager.snapshot().outline_confirmed is False
    assert env.manager.snapshot().creation_allowed is False


def test_psm_write_failure_rolls_back_and_preserves_restorable_backup(env, monkeypatch):
    env.manager.set_project_info(
        project_id="p-old", project_dir=str(env.project_dir), task_id="t-old", source="test"
    )
    path = _state_path(env.project_dir)
    original = path.read_bytes()
    old_state = env.manager.snapshot()
    real_replace = psm_module.os.replace

    def fail_replace(src, dst):
        if Path(dst) == path:
            message = "injected psm replace failure"
            raise OSError(message)
        return real_replace(src, dst)

    monkeypatch.setattr(psm_module.os, "replace", fail_replace)
    result = env.manager.transition(TransitionCommand(
        target_status=ProjectStatus.PLANNING, source="test_write_failure"
    ))

    assert result.code == "PERSISTENCE_FAILED"
    assert env.manager.snapshot() == old_state
    assert path.read_bytes() == original
    assert not Path(str(path) + ".tmp").exists()
    archives = sorted((env.project_dir / "system" / "reflections").glob("*.json"))
    assert archives
    assert archives[-1].read_bytes() == original

    monkeypatch.undo()
    assert env.manager.load_state("p-old") is True
    assert env.manager.snapshot().revision == old_state.revision


def test_task_plan_v0_migration_idempotent_and_unknown_numeric_source(tmp_path):
    project_dir = tmp_path / "project"
    plans_dir = project_dir / "system" / "task_plans"
    plans_dir.mkdir(parents=True)
    path = plans_dir / "t-old.json"
    path.write_text(json.dumps({
        "task_id": "t-old", "project_id": "p-old", "total_chapters": 12,
        "status": "planned",
    }), encoding="utf-8")
    planner = TaskPlanner(project_dir=str(project_dir))

    plan = planner.get_plan("t-old")
    assert plan["total_chapters"] == 12
    assert plan["_plan_schema_version"] == 1
    assert plan["_number_sources"]["total_chapters"]["source"] == "unknown_legacy"
    first_bytes = path.read_bytes()
    first_revision = plan.get("plan_revision")

    assert planner.get_plan("t-old") == plan
    assert path.read_bytes() == first_bytes
    assert plan.get("plan_revision") == first_revision
    backups = list((project_dir / "system" / "backups" / "migrations" / "task_plans").glob("*.bak"))
    assert len(backups) == 1


def test_corrupt_task_plan_is_not_deleted_or_overwritten(tmp_path):
    project_dir = tmp_path / "project"
    plans_dir = project_dir / "system" / "task_plans"
    plans_dir.mkdir(parents=True)
    path = plans_dir / "t-bad.json"
    original = b'{"task_id":"t-bad","total_chapters":'
    path.write_bytes(original)

    planner = TaskPlanner(project_dir=str(project_dir))
    assert path.exists()
    assert path.read_bytes() == original
    assert planner.get_plan("t-bad") == {}
    report = planner.get_recovery_report()
    assert report["code"] == "JSON_CORRUPT"
    assert Path(report["quarantine_path"]).read_bytes() == original
    assert planner.update_plan("t-bad", {"status": "completed"}) is False
    assert path.read_bytes() == original


def test_future_plan_schema_is_rejected_without_rewrite(tmp_path):
    project_dir = tmp_path / "project"
    plans_dir = project_dir / "system" / "task_plans"
    plans_dir.mkdir(parents=True)
    path = plans_dir / "t-future.json"
    original = json.dumps({
        "task_id": "t-future", "_plan_schema_version": 99, "status": "planned",
    }).encode()
    path.write_bytes(original)
    planner = TaskPlanner(project_dir=str(project_dir))

    assert planner.get_plan("t-future") == {}
    assert planner.get_recovery_report()["code"] == "UNSUPPORTED_SCHEMA"
    assert path.read_bytes() == original


def test_task_plan_write_failure_keeps_old_file_and_backup(tmp_path, monkeypatch):
    from core import task_planner as planner_module

    project_dir = tmp_path / "project"
    planner = TaskPlanner(project_dir=str(project_dir))
    plan = {"task_id": "t-write", "project_id": "p-old", "title": "旧标题"}
    assert planner._save_plan(plan) is True
    path = planner._plan_path("t-write")
    original = Path(path).read_bytes()
    real_replace = planner_module.os.replace

    def fail_replace(src, dst):
        if Path(dst) == Path(path):
            message = "injected plan replace failure"
            raise OSError(message)
        return real_replace(src, dst)

    monkeypatch.setattr(planner_module.os, "replace", fail_replace)
    plan["title"] = "不应提交"
    assert planner._save_plan(plan) is False
    assert Path(path).read_bytes() == original
    assert not Path(path + ".tmp").exists()
    backups = list((project_dir / "system" / "backups" / "plan_history").glob("*.bak"))
    assert backups
    expected_hash = hashlib.sha256(original).hexdigest()
    assert any(_sha(item) == expected_hash for item in backups)


def test_interrupted_tmp_is_removed_without_replacing_valid_state(env):
    path = _write_state(env.project_dir, {
        **_v0_state(), "schema_version": 1, "status": "in_progress",
        "outline_confirmed": True, "creation_allowed": True,
    })
    original = path.read_bytes()
    tmp = Path(str(path) + ".tmp")
    tmp.write_text('{"schema_version":1,"status":"completed"}', encoding="utf-8")

    assert env.manager.load_state("p-old") is True
    assert path.read_bytes() == original
    assert not tmp.exists()


def _assert_outline_resolved(manager) -> None:
    assert manager.recovery_required is False
    assert manager.snapshot().outline_confirmed is True
    assert manager.snapshot().creation_allowed is True
    audit = manager.get_recovery_report()
    assert audit["status"] == "RESOLVED"
    assert audit["resolution"]["reviewer"] == "tester"
    assert audit["resolution"]["confirmed"] is True


def test_corrupt_state_preserves_interrupted_tmp_as_recovery_candidate(env):
    path = _state_path(env.project_dir)
    path.write_text('{"status":', encoding="utf-8")
    tmp = Path(str(path) + ".tmp")
    candidate = json.dumps({"schema_version": 1, "project_id": "p-old"}).encode()
    tmp.write_bytes(candidate)

    assert env.manager.load_state("p-old") is False
    report = env.manager.get_recovery_report()
    assert report["code"] == "JSON_CORRUPT"
    assert report["interrupted_candidate"] == str(tmp)
    assert tmp.read_bytes() == candidate
    assert path.read_text(encoding="utf-8") == '{"status":'


def test_explicit_outline_review_unblocks_only_after_confirmation(env):
    data = _v0_state()
    data.update(status="in_progress", outline_confirmed=False, creation_allowed=True)
    _write_state(env.project_dir, data)
    assert env.manager.load_state("p-old") is True
    assert env.manager.recovery_required is True

    denied = env.manager.resolve_outline_confirmation(confirmed=False, reviewer="tester")
    assert denied is False
    assert env.manager.recovery_required is True
    resolved = env.manager.resolve_outline_confirmation(confirmed=True, reviewer="tester")
    assert resolved is True
    _assert_outline_resolved(env.manager)


def test_spec_meta_and_data_migrate_idempotently(tmp_path):
    from core.spec_persistence_manager import SpecPersistenceManager

    manager = SpecPersistenceManager(tmp_path / "app")
    spec_id = "spec-old"
    folder = manager.spec_dir / spec_id
    folder.mkdir(parents=True)
    meta_path = folder / manager.META_FILE
    data_path = folder / "spec_data.json"
    meta_path.write_text(json.dumps({"spec_id": spec_id, "stage": "extracted", "version": 1}), encoding="utf-8")
    data_path.write_text(json.dumps({"title": "旧设定", "total_chapters": 20}), encoding="utf-8")

    loaded = manager.load_spec(spec_id)
    assert loaded is not None
    assert loaded["total_chapters"] == 20
    assert loaded["_number_sources"]["total_chapters"]["source"] == "unknown_legacy"
    assert json.loads(meta_path.read_text(encoding="utf-8"))["_schema_version"] == 1
    meta_bytes = meta_path.read_bytes()
    data_bytes = data_path.read_bytes()

    assert manager.load_spec(spec_id) == loaded
    assert meta_path.read_bytes() == meta_bytes
    assert data_path.read_bytes() == data_bytes


def test_future_spec_meta_schema_is_rejected_without_rewrite(tmp_path):
    from core.spec_persistence_manager import SpecPersistenceManager

    manager = SpecPersistenceManager(tmp_path / "app")
    folder = manager.spec_dir / "spec-future"
    folder.mkdir(parents=True)
    meta_path = folder / manager.META_FILE
    original = json.dumps({
        "spec_id": "spec-future", "_schema_version": 99, "shard_count": 1,
    }).encode()
    meta_path.write_bytes(original)

    assert manager.load_spec("spec-future") is None
    assert manager.get_recovery_report()["code"] == "UNSUPPORTED_SCHEMA"
    assert meta_path.read_bytes() == original


def test_corrupt_spec_data_returns_explicit_recovery_and_preserves_original(tmp_path):
    from core.spec_persistence_manager import SpecPersistenceManager

    manager = SpecPersistenceManager(tmp_path / "app")
    spec_id = "spec-bad"
    folder = manager.spec_dir / spec_id
    folder.mkdir(parents=True)
    (folder / manager.META_FILE).write_text(json.dumps({
        "spec_id": spec_id, "stage": "extracted", "version": 1, "shard_count": 1,
    }), encoding="utf-8")
    data_path = folder / "spec_data.json"
    original = b'{"total_chapters":'
    data_path.write_bytes(original)

    assert manager.load_spec(spec_id) is None
    report = manager.get_recovery_report()
    assert report["code"] == "JSON_CORRUPT"
    assert Path(report["quarantine_path"]).read_bytes() == original
    assert data_path.read_bytes() == original
