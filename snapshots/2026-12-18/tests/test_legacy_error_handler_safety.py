"""Legacy ErrorHandler persistence and path-safety regressions."""
import json
import os

import pytest

from core.error_handler import ErrorHandler


@pytest.fixture
def errors(tmp_path, monkeypatch):
    monkeypatch.setattr("core.error_handler.TASK_TRACKING_DIR", str(tmp_path / "tracking"))
    return ErrorHandler()


def test_record_with_hostile_task_id_is_persisted_and_queryable(errors, tmp_path):
    task_id = "../escape/../../outside"
    error_id = errors.record_error(
        task_id=task_id, chapter_num=3,
        error_type="generation_failed", error_message="boom",
    )

    assert error_id
    stored = errors._load_error_record(error_id)
    assert stored is not None and stored["task_id"] == task_id
    unresolved = errors.get_unresolved_errors(task_id)
    assert [item["error_id"] for item in unresolved] == [error_id]
    assert list((tmp_path / "tracking" / "error_logs").glob("*.json"))
    assert not (tmp_path / "outside").exists()


def test_error_id_cannot_read_outside_error_log(errors, tmp_path):
    secret = tmp_path / "secret.json"
    secret.write_text(json.dumps({"resolved": False, "secret": True}), encoding="utf-8")

    assert errors._load_error_record("../../secret") is None
    assert errors.should_retry("../../secret") is False
    assert errors.mark_resolved("../../secret", "bad") is False


def test_corrupt_record_is_skipped_and_report_is_atomic(errors):
    task_id = "normal-task"
    first_id = errors.record_error(task_id, 1, "validation_failed", "bad")
    corrupt = os.path.join(errors.error_log_dir, "error_corrupt.json")
    with open(corrupt, "w", encoding="utf-8") as handle:
        handle.write("{broken")

    report = errors.generate_error_report(task_id)
    assert report["total_errors"] == 1
    assert errors.get_unresolved_errors(task_id)[0]["error_id"] == first_id
    report_path = os.path.join(errors.error_log_dir, f"error_report_{task_id}.json")
    with open(report_path, encoding="utf-8") as handle:
        assert json.load(handle)["total_errors"] == 1


def test_failed_atomic_replace_preserves_previous_record(errors, monkeypatch):
    error_id = errors.record_error("task", 2, "generation_failed", "first")
    path = os.path.join(errors.error_log_dir, f"{error_id}.json")
    before = open(path, encoding="utf-8").read()

    def fail_replace(src, dst):
        raise OSError("simulated replace failure")

    monkeypatch.setattr("core.error_handler.os.replace", fail_replace)
    assert errors.mark_resolved(error_id, "must-not-persist") is False
    assert open(path, encoding="utf-8").read() == before


def test_report_and_recovery_paths_stay_inside_their_roots(errors, tmp_path):
    task_id = "../../outside-task"
    errors.record_error(task_id, 1, "file_write_failed", "disk")
    report = errors.generate_error_report(task_id)
    assert report["total_errors"] == 1

    backup = errors.backup_failed_chapter(task_id, 1, "draft")
    assert backup is not None
    recovery_root = os.path.abspath(errors.recovery_dir)
    assert os.path.commonpath([recovery_root, os.path.abspath(backup)]) == recovery_root
    assert not (tmp_path / "outside-task").exists()


def test_generation_failure_suggestion_uses_local_gguf(errors):
    suggestion = errors._generate_recovery_suggestions(
        [{"error_type": "generation_failed"}] * 4
    )[0]
    assert "local_gguf" in suggestion
    assert "Vulkan" in suggestion
    assert "Ollama" not in suggestion
