"""BookRun 严格正式本、标注本与次级产出的导出边界。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from tests.book_run_package_fixtures import package_adapter as _package_adapter
from tests.book_run_package_fixtures import package_report as _package_report


def test_work_package_exports_all_classes_and_rejects_incomplete_formal(tmp_path):
    adapter = _package_adapter(tmp_path)
    states = {1: "passed", 2: "secondary_prose", 3: "secondary_outline", 4: "failed", 5: "missing"}
    result = adapter.export_work_package({"run_id": "classes", "task_id": "t"}, _package_report(adapter, states), [])
    root = Path(result["root"])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert result["success"] is True
    assert result["formal_complete"] is False
    assert manifest["success"] is True
    assert manifest["complete"] is False  # 目标5章中S2/failed/missing未进入可读合订。
    assert manifest["labeled_complete"] is False
    assert manifest["work_package_count"] == 4  # formal/S1/S2/failed各写出1个artifact，missing只写清单。
    assert len(manifest["chapters"]) == 5
    assert (root / "01_正式与标注正文" / "第001章.md").is_file()
    assert (root / "02_S1次级正文_不入正式全本" / "第002章_次级产出.md").is_file()
    assert list((root / "03_S2次级章纲_不是正文").glob("第003章*"))
    assert list((root / "04_失败候选_未accepted").glob("第004章*"))
    assert (root / "05_缺失清单" / "第005章_缺失.json").is_file()
    assert manifest["s1_in_formal"] is False
    assert manifest["s2_counted_as_prose"] is False

def test_work_package_labeled_and_missing_sources_are_visible(tmp_path):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: "locally_modified"})
    result = adapter.export_work_package({"run_id": "labeled", "task_id": "t"}, report, [])
    assert result["success"] is True
    assert result["formal_complete"] is False
    assert "未经新质量链验证" in (Path(result["root"]) / "01_正式与标注正文" / "第001章.md").read_text(encoding="utf-8")
    absent = tmp_path / "absent.md"
    report["chapters"]["1"]["filepath"] = str(absent)
    errors = []
    failed = adapter.export_work_package({"run_id": "missing", "task_id": "t"}, report, errors)
    assert failed["success"] is False
    assert failed["formal_complete"] is False
    assert errors
    assert any(item["chapter"] == 1 for item in failed["failed"])

def test_work_package_strict_and_labeled_manuscripts_are_separate(tmp_path):
    adapter = _package_adapter(tmp_path)
    states = {1: "passed", 2: "tolerated", 3: "locally_modified"}
    result = adapter.export_work_package({"run_id": "split", "task_id": "t"}, _package_report(adapter, states), [])
    root = Path(result["root"])
    strict = (root / "严格formal合订" / "测试书_合订.md").read_text(encoding="utf-8")
    labeled = (root / "带标注交付合订" / "测试书_合订.md").read_text(encoding="utf-8")
    assert "第1章正文" in strict
    assert "第2章正文" not in strict
    assert "第3章正文" not in strict
    assert all(f"第{n}章正文" in labeled for n in (1, 2, 3))
    assert "豁免" in labeled
    assert "未经新质量" in labeled
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["formal_manuscript"] == ""
    assert manifest["formal_export"]["exported"] == [1]
    assert manifest["delivery_status"] == "complete_with_labels"
    assert manifest["complete_with_labels"] is True
    assert Path(manifest["labeled_manuscript"]).parent.name == "带标注交付合订"

@pytest.mark.parametrize("state", ["passed", "accepted_ai", "accepted_user"])
def test_work_package_all_formal_states_promote_formal_manuscript(tmp_path, state):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: state})
    report["counts"].update(secondary_prose=0, secondary_outline=0)
    result = adapter.export_work_package({"run_id": f"formal-{state}", "task_id": "t"}, report, [])
    assert result["formal_complete"] is True
    assert result["complete"] is True
    assert result["delivery_status"] == "formal_complete"
    assert result["complete_with_labels"] is False
    assert Path(result["formal_manuscript"]).parent.name == "严格formal合订"
    assert result["formal_export"]["missing"] == []
    assert result["formal_export"]["failed"] == []


def test_controller_workpackage_empty_run_id_selects_latest_task_run(tmp_path):
    from types import SimpleNamespace

    from core.ai_controller_writing_entry_mixin import AIWritingEntryMixin

    project = tmp_path / "project"
    reports = project / "system" / "book_runs" / "reports"
    reports.mkdir(parents=True)
    for run_id, task_id, updated in (
        ("run-old", "task-a", "2026-12-15T10:00:00+00:00"),
        ("run-new", "task-a", "2026-12-15T12:00:00+00:00"),
        ("run-other", "task-b", "2026-12-15T13:00:00+00:00"),
    ):
        (project / "system" / "book_runs" / f"{run_id}.json").write_text(json.dumps({
            "run_id": run_id, "task_id": task_id, "status": "blocked", "updated_at": updated,
        }), encoding="utf-8")
        (reports / f"{run_id}_report.json").write_text("{}", encoding="utf-8")

    controller = cast(Any, AIWritingEntryMixin)
    store = controller._book_run_store(SimpleNamespace(
        _current_book_project_dir=lambda: str(project),
    ), str(project))
    host = SimpleNamespace(
        current_task_id="task-a",
        current_book_run_id="",
        _current_book_project_dir=lambda: str(project),
        _book_run_store=lambda project_dir="": store,
        get_active_book_run=lambda run_id="": None,
    )
    result = controller._export_workpackage(host, "")
    assert result["status"] == "accepted"
    assert result["run_id"] == "run-new"
    assert result["run_status"] == "blocked"
    assert "事故" in result["selection_note"] or "非完成态" in result["selection_note"]

    host.current_task_id = "task-missing"
    result = controller._export_workpackage(host, "")
    assert result["status"] == "run_not_found"
    assert result["code"] == "no_task_book_run"
    assert "全书导出" in result["message"]
