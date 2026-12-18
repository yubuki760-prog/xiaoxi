"""BookRun finalize 必须复用统一字数对账，并兼容 run20 的 total_words 字段。"""
from __future__ import annotations

import json
from types import SimpleNamespace

from core.book_run_adapter import ActiveChainBookAdapter


def _adapter(project_dir, task_plan):
    adapter = object.__new__(ActiveChainBookAdapter)
    adapter.project_dir = project_dir
    adapter.task_plan = task_plan
    return adapter


def test_finalize_uses_project_total_words_and_excludes_secondary(tmp_path):
    (tmp_path / "project_plan.json").write_text(json.dumps({
        "chapter_count": 20, "total_words": 600, "words_per_chapter": 30,
    }), encoding="utf-8")
    formal = tmp_path / "formal.md"
    formal.write_text("正" * 300, encoding="utf-8")
    secondary = tmp_path / "secondary.md"
    secondary.write_text("次" * 200, encoding="utf-8")
    report = {"chapters": {
        "1": {"state": "accepted_ai", "filepath": str(formal)},
        "2": {"state": "secondary_prose", "filepath": str(secondary)},
    }}

    words = _adapter(tmp_path, {"chapter_count": 20, "total_words": 600})._reconcile_words({}, report)

    assert words["expected_words"] == 600
    assert words["actual_words"] == 300
    assert words["secondary_words"] == 200
    assert words["formal_chapters"] == 1
    assert words["secondary_chapters"] == 1
    assert words["minimum_words"] == 540
    assert words["target_met"] is False
    assert words["deviation_ratio"] == -0.5
    assert words["advice"]


def test_latest_status_projection_preserves_planned_chapter_count_and_records_conflict(tmp_path):
    from core.book_run_task_status import apply_latest_book_run_status

    plan = {
        "task_id": "task-final", "status": "in_progress", "total_chapters": 10,
        "chapter_count": 20, "project_dir": str(tmp_path),
    }
    export_dir = tmp_path / "06_导出"
    export_dir.mkdir()
    report = {
        "task_id": "task-final", "status": "completed", "counts": {"formal": 10},
        "chapters": {}, "export": {"formal_complete": False, "labeled_complete": True},
        "word_reconciliation": {"target_met": False},
    }
    (export_dir / "BookRun_run-final_task-final_最终报告.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8",
    )

    updated = apply_latest_book_run_status(plan, tmp_path)

    assert updated["total_chapters"] == 20
    assert updated["chapter_count"] == 20
    projection = updated["book_run_status_projection"]
    assert projection["planned_total_chapters"] == 20
    assert projection["previous_task_total_chapters"] == 10
    assert projection["chapter_count_conflict"] is True


def test_recovery_persists_chapter_count_even_when_status_unchanged(tmp_path, monkeypatch):
    from core import book_run_task_status as status_module
    from core.ai_controller_recovery_support import _recover_task_from_outline_plan_hit

    plan_path = tmp_path / "task_plan.json"
    plan_path.write_text(json.dumps({
        "task_id": "task-final", "status": "outline_generated", "total_chapters": 10,
        "chapter_count": 20, "project_dir": str(tmp_path),
    }), encoding="utf-8")
    report = {
        "task_id": "task-final", "status": "completed", "counts": {"formal": 10},
        "chapters": {}, "export": {"formal_complete": False},
        "word_reconciliation": {"target_met": False},
    }
    monkeypatch.setattr(status_module, "load_latest_book_run_report", lambda *_args: report)

    class Planner:
        def __init__(self):
            self.updates = []

        def update_plan_status(self, task_id, status, extra=None):
            self.updates.append((task_id, status, extra))
            saved = json.loads(plan_path.read_text(encoding="utf-8"))
            saved.update({"status": status, **(extra or {})})
            plan_path.write_text(json.dumps(saved), encoding="utf-8")

        def update_plan(self, task_id, values):
            saved = json.loads(plan_path.read_text(encoding="utf-8"))
            saved.update(values)
            plan_path.write_text(json.dumps(saved), encoding="utf-8")

    controller = SimpleNamespace(
        task_planner=Planner(), _log=lambda *_args, **_kwargs: None,
        project_state=None, current_project_id="project",
    )
    result = _recover_task_from_outline_plan_hit(
        controller, str(tmp_path), str(plan_path), "outline.json",
    )

    assert result["task_plan"]["total_chapters"] == 20
    saved = json.loads(plan_path.read_text(encoding="utf-8"))
    assert saved["total_chapters"] == 20
    assert len(controller.task_planner.updates) == 1


def test_recovered_plan_total_chapters_syncs_psm(tmp_path, monkeypatch):
    from core.ai_controller_project_state_mixin import AIProjectStateSyncMixin

    class PSM:
        def __init__(self):
            self.total_chapters = 10
            self.total_volumes = 1
            self.calls = []

        def get_state(self):
            return self

        def set_progress(self, **kwargs):
            self.calls.append(kwargs)
            self.total_chapters = kwargs["total_chapters"]

    controller = SimpleNamespace(
        project_state=PSM(),
        _accepted_completed_count=lambda _task, _total: (None, None),
    )
    plan = {
        "total_chapters": 20, "total_volumes": 1,
        "book_run_status_projection": {
            "chapter_count_conflict": True, "planned_total_chapters": 20,
        },
    }

    AIProjectStateSyncMixin._psm_apply_recovered_progress(controller, plan)

    assert controller.project_state.total_chapters == 20
    assert controller.project_state.calls[-1]["source"] == "book_run_plan_reconciliation"


def test_psm_total_chapters_compensates_after_conflict_flag_clears():
    """run20：task_plan 已持久化20且 conflict=false，PSM 仍停在10也必须补偿。"""
    from core.ai_controller_project_state_mixin import AIProjectStateSyncMixin

    class PSM:
        def __init__(self):
            self.total_chapters = 10
            self.total_volumes = 0
            self.calls = []

        def get_state(self):
            return self

        def set_progress(self, **kwargs):
            self.calls.append(kwargs)
            self.total_chapters = kwargs["total_chapters"]

    controller = SimpleNamespace(
        project_state=PSM(),
        _accepted_completed_count=lambda _task, _total: (None, None),
    )
    plan = {
        "total_chapters": 20,
        "book_run_status_projection": {
            "chapter_count_conflict": False, "planned_total_chapters": 20,
            "run_status": "completed", "delivery_complete": False,
        },
    }

    AIProjectStateSyncMixin._psm_apply_recovered_progress(controller, plan)

    assert controller.project_state.total_chapters == 20
    assert controller.project_state.calls == [{
        "total_chapters": 20, "total_volumes": None, "completed_chapters": None,
        "source": "book_run_plan_reconciliation",
    }]


def test_psm_reconciliation_never_shrinks_or_uses_stale_projection():
    from core.ai_controller_project_state_mixin import AIProjectStateSyncMixin

    class PSM:
        def __init__(self, total):
            self.total_chapters = total
            self.total_volumes = 1
            self.calls = []

        def get_state(self):
            return self

        def set_progress(self, **kwargs):
            self.calls.append(kwargs)

    bigger = SimpleNamespace(
        project_state=PSM(30),
        _accepted_completed_count=lambda _task, _total: (None, None),
    )
    AIProjectStateSyncMixin._psm_apply_recovered_progress(bigger, {
        "total_chapters": 20,
        "book_run_status_projection": {"planned_total_chapters": 20},
    })
    assert bigger.project_state.calls == []

    stale = SimpleNamespace(
        project_state=PSM(10),
        _accepted_completed_count=lambda _task, _total: (None, None),
    )
    AIProjectStateSyncMixin._psm_apply_recovered_progress(stale, {
        "total_chapters": 10,
        "book_run_status_projection": {"planned_total_chapters": 20},
    })
    assert stale.project_state.calls == []
