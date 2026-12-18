"""PSM 总章数从同一计划统一同步并保留来源（GI-20261213-175154-3a5daa）。

读法：计划总数统一按 total_chapters|chapter_count 解析；PSM 停在旧值时向上补齐（禁止缩小/清零），
来源记 source。既有契约见 tests/test_book_run_word_finalize_unified.py（BookRun 投影补偿优先）。
"""
from __future__ import annotations

from core.ai_controller_project_state_mixin import AIProjectStateSyncMixin


class _PSM:
    def __init__(self, total: int):
        self.total_chapters = total
        self.total_volumes = 1
        self.calls = []

    def get_state(self):
        return self

    def set_progress(self, **kwargs):
        self.calls.append(kwargs)


class _Host(AIProjectStateSyncMixin):
    def __init__(self, total: int):
        self.project_state = _PSM(total)

    def _accepted_completed_count(self, active_task: dict, total: int) -> tuple[int | None, int | None]:
        del active_task, total
        return None, None

    def _log(self, *_args, **_kwargs):
        pass


def _host(total: int) -> _Host:
    return _Host(total)


def test_chapter_count_only_plan_bumps_stale_psm_without_projection():
    """run20：计划只有 chapter_count=20 且无 BookRun 投影时，PSM=10 也必须补偿到 20。"""
    host = _host(10)
    host._psm_apply_recovered_progress({"chapter_count": 20})
    assert host.project_state.calls[-1]["total_chapters"] == 20
    assert host.project_state.calls[-1]["source"] == "plan_total_reconciliation"


def test_plan_total_reconciliation_records_source():
    host = _host(10)
    host._psm_apply_recovered_progress({"total_chapters": 20})
    assert host.project_state.calls == [{
        "total_chapters": 20, "total_volumes": None, "completed_chapters": None,
        "source": "plan_total_reconciliation",
    }]


def test_plan_total_never_shrinks_psm():
    host = _host(30)
    host._psm_apply_recovered_progress({"chapter_count": 20})
    assert host.project_state.calls == []


def test_plan_total_absent_or_zero_does_not_clear_psm():
    for plan in ({}, {"chapter_count": 0}, {"total_chapters": 0, "chapter_count": ""}):
        host = _host(10)
        host._psm_apply_recovered_progress(plan)
        assert host.project_state.calls == [], plan


def test_book_run_projection_path_keeps_its_source():
    """投影补偿优先且来源保持 book_run_plan_reconciliation（既有契约不回归）。"""
    host = _host(10)
    host._psm_apply_recovered_progress({
        "chapter_count": 20,
        "book_run_status_projection": {"planned_total_chapters": 20},
    })
    assert host.project_state.calls[-1]["source"] == "book_run_plan_reconciliation"
