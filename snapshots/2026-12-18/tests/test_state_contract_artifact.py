"""Task 5 状态字段矩阵与命令契约的一致性测试。

这些测试固定“当前事实”和“目标契约”的边界；旧数据迁移、写失败和跨进程
并发的运行时验收属于 Task 8，不在此用文档解析冒充。
"""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from core import project_state_manager as psm_module
from core.project_state_manager import (
    VALID_TRANSITIONS,
    ProjectState,
    ProjectStateManager,
    ProjectStatus,
)

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = ROOT / "test_output" / "架构重建_20261204"
FIELD_MATRIX_PATH = ARTIFACT_DIR / "state_field_matrix.json"
COMMAND_CONTRACT_PATH = ARTIFACT_DIR / "state_command_contract.json"

REQUIRED_FIELD_KEYS = {
    "field",
    "authority",
    "persistence",
    "readers",
    "writers",
    "sync_direction",
    "compat_copies",
    "risk",
    "migration_command",
    "delete_condition",
}
REQUIRED_COMMAND_KEYS = {
    "name",
    "authority",
    "privilege",
    "input",
    "preconditions",
    "postconditions",
    "idempotency",
    "events",
    "persistence",
    "failure",
}
REQUIRED_COMMANDS = {
    "OpenProject",
    "CloseProject",
    "BindTask",
    "ConfirmSpec",
    "RecordOutlineObservation",
    "ConfirmOutline",
    "RevokeOutlineConfirmation",
    "StartWriting",
    "Pause",
    "Resume",
    "CompleteProject",
    "MarkError",
    "RecordChapterCompleted",
    "RebuildProgress",
    "GrantWritingAccess",
    "RevokeWritingAccess",
    "UpdatePlanCounts",
    "ForceRecover",
    "MigrateLegacyState",
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def field_matrix() -> dict:
    return _load(FIELD_MATRIX_PATH)


@pytest.fixture
def command_contract() -> dict:
    return _load(COMMAND_CONTRACT_PATH)


@pytest.fixture
def manager(tmp_path, monkeypatch):
    ProjectStateManager.reset_instance_for_test()
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy_states")
    instance = ProjectStateManager()
    instance.initialize()
    monkeypatch.setattr(instance, "_sync_to_state_bus_locked", lambda: None)
    instance.set_project_info(
        project_id="proj-contract",
        task_id="task-contract",
        project_dir=str(tmp_path),
        title="契约测试",
        source="test",
    )
    yield instance
    ProjectStateManager.reset_instance_for_test()


def _force_status(manager: ProjectStateManager, status_value: str) -> None:
    if status_value == ProjectStatus.NONE.value:
        return
    target = ProjectStatus(status_value)
    assert manager.transition_to(
        target, reason="arrange characterization case", source="test_setup", force=True
    )


def _field_gaps(item: dict, owners: set[str]) -> list[str]:
    gaps = sorted(REQUIRED_FIELD_KEYS - set(item))
    if item.get("authority") not in owners:
        gaps.append("authority:not_registered")
    for key in ("readers", "writers", "sync_direction", "delete_condition"):
        if not item.get(key):
            gaps.append(f"{key}:empty")
    persistence = item.get("persistence")
    if not isinstance(persistence, dict) or not {"current", "target"}.issubset(persistence):
        gaps.append("persistence:current_or_target_missing")
    return gaps


def test_field_matrix_covers_every_psm_field_with_one_owner(field_matrix):
    fields = field_matrix["fields"]
    by_name = {item["field"]: item for item in fields}
    mapped_psm_fields = {
        psm_name for item in fields for psm_name in item.get("psm_fields", [])
    }
    actual_psm_fields = {item.name for item in dataclasses.fields(ProjectState)}
    owners = set(field_matrix["authority_owners"])
    gaps = {item["field"]: _field_gaps(item, owners) for item in fields}
    assert len(by_name) == len(fields), "字段矩阵存在重复 field"
    assert mapped_psm_fields == actual_psm_fields
    assert len(actual_psm_fields) == 24
    assert not {name: problems for name, problems in gaps.items() if problems}


def test_field_matrix_separates_lifecycle_from_other_state_domains(field_matrix):
    by_name = {item["field"]: item for item in field_matrix["fields"]}
    expected = {
        "project_lifecycle_status": ("authority", "PSM"),
        "outline_confirmed": ("authority", "PSM"),
        "creation_allowed": ("authority", "WritingReadinessPolicy"),
        "total_chapters": ("authority", "task_planner"),
        "completed_chapters": ("authority", "chapter_repository"),
        "accepted_chapter_commit": ("category", "chapter_fact"),
        "spec_payload": ("category", "spec_content"),
    }
    actual = {name: by_name[name][key] for name, (key, _) in expected.items()}
    assert actual == {name: value for name, (_, value) in expected.items()}
    excluded = {item["domain"] for item in field_matrix["excluded_state_domains"]}
    assert excluded.issuperset(
        {"narrative_world", "conversation", "request_runtime", "gui_view", "caches"}
    )


def _command_gaps(command: dict) -> list[str]:
    gaps = sorted(REQUIRED_COMMAND_KEYS - set(command))
    for key in ("idempotency", "failure", "persistence"):
        if not command.get(key):
            gaps.append(f"{key}:empty")
    return gaps


def test_command_contract_has_boundaries_and_all_required_commands(command_contract):
    commands = command_contract["commands"]
    names = {item["name"] for item in commands}
    gaps = {item["name"]: _command_gaps(item) for item in commands}
    common = set(command_contract["common_command_fields"])
    assert names.issuperset(REQUIRED_COMMANDS)
    assert not {name: problems for name, problems in gaps.items() if problems}
    assert command_contract["persistence_schema_version_target"] == 1
    assert command_contract["persistence_schema_version_current"] is None
    assert common.issuperset({"command_id", "expected_revision", "source", "reason"})


def test_transition_table_matches_real_project_status_machine(command_contract):
    expected = command_contract["transition_matrix_current"]
    actual = {
        status.value: {target.value for target in targets}
        for status, targets in VALID_TRANSITIONS.items()
    }
    assert set(expected) == {status.value for status in ProjectStatus}
    assert {status: set(targets) for status, targets in expected.items()} == actual
    for status in ProjectStatus:
        assert status.value in expected


def _catalog_gaps(cases: list[dict], error_codes: set[str]) -> tuple[dict, list[str]]:
    unknown_codes = {
        case["case_id"]: case["expected_code"]
        for case in cases
        if case["expected_code"] not in error_codes
    }
    legacy_samples = " ".join(
        case.get("sample", "") for case in cases if case["category"] == "legacy_import"
    )
    required = ("missing optional fields", "status=writing", "unknown status", "corrupt JSON")
    return unknown_codes, [phrase for phrase in required if phrase not in legacy_samples]


def test_case_catalog_covers_tr5_categories_and_known_error_codes(command_contract):
    cases = command_contract["cases"]
    categories = {case["category"] for case in cases}
    case_ids = [case["case_id"] for case in cases]
    unknown_codes, missing_samples = _catalog_gaps(
        cases, set(command_contract["error_codes"])
    )
    assert categories.issuperset(
        {"normal", "illegal", "force_recovery", "duplicate", "legacy_import"}
    )
    assert len(case_ids) == len(set(case_ids))
    assert not unknown_codes
    assert not missing_samples


@pytest.mark.parametrize(
    "case",
    [
        case
        for case in _load(COMMAND_CONTRACT_PATH)["cases"]
        if case.get("executable_by")
        in {
            "current_psm.transition_to",
            "current_psm.transition_to_force",
            "current_psm.set_outline_confirmed",
        }
    ],
    ids=lambda case: case["case_id"],
)
def test_current_psm_executable_state_cases(manager, case):
    _force_status(manager, case["from"])
    events = []
    manager.subscribe("contract_test", lambda old, new: events.append((old.status, new.status)))
    history_before = len(manager.get_state().status_history)

    target = case["target"]
    if case["executable_by"] == "current_psm.set_outline_confirmed":
        result = manager.set_outline_confirmed(True, source="contract_test")
    else:
        force = case["category"] == "force_recovery"
        result = manager.transition_to(
            ProjectStatus(target),
            reason=case["case_id"],
            source="contract_test",
            force=force,
        )

    actual_code = (
        ("NOOP" if case["from"] == target else "OK") if result else "ILLEGAL_TRANSITION"
    )
    assert actual_code == case["expected_code"]
    assert manager.get_status().value == case["expected_status"]
    assert len(manager.get_state().status_history) - history_before == case["expected_history_delta"]
    assert len(events) == case["expected_event_count"]


def test_known_deviations_are_explicit_and_assigned(field_matrix):
    deviations = {item["id"]: item for item in field_matrix["known_deviations"]}
    assert {"D5-001", "D5-002", "D5-003", "D5-005"} <= set(deviations)
    for item in deviations.values():
        assert item["fix_task"] in {"Task 6", "Task 6/7", "Task 6/8", "Task 6/12", "Task 7"}
        assert item["reproduction"]

    current = _load(COMMAND_CONTRACT_PATH)["current_characterization"]
    assert current["schema_version_present"] is False
    assert current["revision_present"] is False
    assert current["compat_status_setter_uses_force"] is True
    assert "set_progress" in current["old_state_snapshot_defect"]
