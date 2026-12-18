"""P368: 大纲应用服务恢复/存在性检查对坏 plan、坏目录安全。"""
from __future__ import annotations

from types import SimpleNamespace

from core.outline_application_service import OutlineApplicationService


class _Planner:
    def __init__(self, plan=None):
        self.plan = plan
        self.saved = []

    def get_plan(self, task_id):
        return self.plan

    def _save_plan(self, plan):
        self.saved.append(plan)


def _service(plan=None, **ports):
    host = SimpleNamespace(
        task_planner=_Planner(plan),
        outline_manager=None,
        current_project_dir="",
        current_project_id="",
        _log=lambda *args, **kwargs: None,
        **ports,
    )
    return OutlineApplicationService(host)


def test_disk_existence_invalid_paths_do_not_raise(tmp_path):
    service = _service()
    assert service._disk_outline_exists("t", {"project_dir": "\x00bad"}) is False
    assert service._disk_outline_exists("t", {"project_dir": 7}) is False
    assert service._disk_outline_exists("t", None) is False
    assert service._outline_file_exists(None) is False
    assert service._outline_file_exists({"project_dir": "\x00bad"}) is False

    outline = tmp_path / "01_大纲"
    outline.mkdir()
    (outline / "machine_outline.json").write_text("12345678901", encoding="utf-8")
    assert service._disk_outline_exists("t", {"project_dir": str(tmp_path)}) is True
    assert service._outline_file_exists({"project_dir": str(tmp_path)}) is True


def test_plan_for_existence_non_mapping_returns_empty():
    service = _service(plan=["bad"])
    assert service._plan_for_existence("t") == {}


def test_repair_non_mapping_plan_is_noop():
    service = _service()
    for plan in (None, [], "bad"):
        assert service.repair_status(plan, "t") is plan


def test_merge_recovered_plan_filters_bad_pending_rows():
    merged = OutlineApplicationService._merge_recovered_plan(
        [None, 7, {"task_id": "old"}, {"task_id": "same"}],
        {"task_id": "same", "status": "planned"},
    )
    assert len(merged) == 2
    assert merged[0]["task_id"] == "same"
    assert merged[1]["task_id"] == "old"


def test_recovery_non_mapping_result_returns_empty():
    service = _service(_recover_task_from_project_directory=lambda: None)
    assert service._recover_pending_project() == []
    service = _service(_recover_task_from_project_directory=list)
    assert service._recover_pending_project() == []


def test_same_directory_bad_values_false():
    assert OutlineApplicationService._same_directory(None, "x") is False
    assert OutlineApplicationService._same_directory("\x00", "x") is False
