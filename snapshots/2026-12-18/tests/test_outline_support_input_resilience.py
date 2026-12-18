"""P365: 待确认大纲计划与确认词路由的坏输入隔离。"""
from __future__ import annotations

from core.ai_controller_outline_support import (
    _outline_ready_match,
    _pending_outline_plan_active_pid_matches,
    _pending_outline_plan_ex_hash,
    _pending_outline_plan_outline_file_exists,
    _pending_outline_plan_pid_match,
    _pending_outline_plan_repair_status,
    _pending_outline_plan_sort_key,
    _pending_outline_plan_sum_vol_chapters,
)


class _Manager:
    def __init__(self, outline=None, error=None):
        self.outline = outline
        self.error = error
        self.saved_dirs = []

    def get_outline(self, tid):
        if self.error:
            raise self.error
        return self.outline

    def _get_real_project_dir(self, tid):
        return None


class _Self:
    def __init__(self, manager=None, planner=None):
        self.outline_manager = manager
        self.task_planner = planner
        self.logs = []

    def _log(self, *args, **kwargs):
        self.logs.append(args)


def test_sum_volumes_ignores_none_bad_rows_and_bad_estimated_chapters():
    assert _pending_outline_plan_sum_vol_chapters(None) == 0
    assert _pending_outline_plan_sum_vol_chapters({}) == 0
    assert _pending_outline_plan_sum_vol_chapters([
        None, 7, {}, {"estimated_chapters": None},
        {"estimated_chapters": "12"}, {"estimated_chapters": -3},
        {"estimated_chapters": 5.9},
    ]) == 17  # safe_int 既有契约：5.9 截断为 5，不改变合法数值口径


def test_sort_key_bad_plan_rows_do_not_crash():
    rows = [None, 7, {}, {"project_id": None}, {"project_id": "p", "status": None}]
    keys = [_pending_outline_plan_sort_key(row, "p") for row in rows]
    assert len(keys) == 5
    assert all(isinstance(key, tuple) for key in keys)


def test_hash_and_pid_match_bad_values():
    assert _pending_outline_plan_ex_hash(None) == ""
    assert _pending_outline_plan_ex_hash(7) == ""
    assert _pending_outline_plan_pid_match(None, "p") is False
    assert _pending_outline_plan_pid_match("project_abcd1234", "abcd1234") is True
    assert _pending_outline_plan_active_pid_matches(None, None) is True
    assert _pending_outline_plan_active_pid_matches("a", "b") is False


def test_outline_file_exists_bad_project_dir_and_manager_errors(tmp_path):
    stub = _Self()
    assert _pending_outline_plan_outline_file_exists(stub, None) is False
    assert _pending_outline_plan_outline_file_exists(stub, {"project_dir": "\x00bad"}) is False
    plan = {"project_dir": str(tmp_path)}
    assert _pending_outline_plan_outline_file_exists(stub, plan) is False
    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text("12345678901", encoding="utf-8")
    assert _pending_outline_plan_outline_file_exists(stub, plan) is True

    stub.outline_manager = _Manager(error=RuntimeError("boom"))
    assert _pending_outline_plan_outline_file_exists(stub, {}, "t1") is False


def test_repair_status_bad_plan_does_not_write_or_raise():
    stub = _Self(manager=_Manager(error=RuntimeError("boom")))
    assert _pending_outline_plan_repair_status(stub, None, "t") is None
    plan = {"status": "planned", "total_chapters": None}
    repaired = _pending_outline_plan_repair_status(stub, plan, "t")
    assert repaired["status"] == "outline_generated"


def test_repair_total_chapters_bad_volume_shape():
    outline = {"volumes": [None, {"estimated_chapters": "20"}], "words_per_chapter": None}
    stub = _Self(manager=_Manager(outline=outline))
    plan = {"status": "planned", "total_chapters": 1}
    _pending_outline_plan_repair_status(stub, plan, "t")
    assert plan["total_chapters"] == 20


def test_ready_match_none_and_non_string_inputs():
    for value in (None, 7, ["确认"], {"text": "继续"}):
        is_batch, is_confirm, kind = _outline_ready_match(value)
        assert isinstance(is_batch, bool)
        assert isinstance(is_confirm, bool)
        assert kind in {"exact", "strong", "medium", "none"}
    assert _outline_ready_match("确认")[1] is True
