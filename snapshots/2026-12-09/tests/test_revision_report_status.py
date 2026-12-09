"""修订报告状态迁移，不把历史预览误判为 rejected。"""
from __future__ import annotations

import json
from pathlib import Path

from core.prose_reading_app import ReadingApplicationService as ReadingApp


def _app(tmp_path: Path):
    chapter_dir = tmp_path / "02_章节" / "第001章"
    report_dir = chapter_dir / "system" / "revision_reports"
    report_dir.mkdir(parents=True)
    app = object.__new__(ReadingApp)
    app.project_dir = tmp_path
    app.chapter = 1
    return app, report_dir


def test_legacy_adopted_false_is_preview_not_rejected(tmp_path):
    app, report_dir = _app(tmp_path)
    path = report_dir / "old.json"
    path.write_text(json.dumps({
        "candidate_hash": "abc", "adopted": False, "run_id": ":prepare:",
        "report_path": str(path),
    }), encoding="utf-8")
    report = app._find_report(candidate_hash="abc")
    assert report["status"] == "legacy_preview"


def test_prepared_adopted_reverted_statuses_persist(tmp_path):
    app, report_dir = _app(tmp_path)
    path = report_dir / "new.json"
    path.write_text(json.dumps({
        "candidate_hash": "def", "status": "prepared", "report_path": str(path),
    }), encoding="utf-8")
    report = app._find_report(candidate_hash="def")
    app._mark_report(report, adopted=True, status="adopted",
                     literary_quality_reevaluated=False)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["status"] == "adopted" and saved["adopted"] is True
    app._mark_report(report, adopted=False, reverted=True, status="reverted")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["status"] == "reverted" and saved["adopted"] is False


def test_failed_adoption_does_not_mark_adopted(tmp_path):
    app, report_dir = _app(tmp_path)
    path = report_dir / "x.json"
    path.write_text(json.dumps({"candidate_hash": "x", "status": "prepared"}), encoding="utf-8")
    report = {"candidate_hash": "x", "report_path": str(path)}
    app._record_report_status(
        {"action": "adopt_revision", "payload": {"candidate_hash": "x"}},
        {"status": "conflict"},
    )
    assert "adopted" not in json.loads(path.read_text(encoding="utf-8"))
    assert report["candidate_hash"] == "x"
