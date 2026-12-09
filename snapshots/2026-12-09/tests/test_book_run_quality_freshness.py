"""BookRun 汇总：历史质检分数不得冒充当前 accepted 正文的有效证据。"""

import json
from pathlib import Path

from core.audit_freshness import book_run_quality_freshness
from core.book_run import render_report_markdown
from core.chapter_state_store import ChapterStateStore
from core.project_layout import ProjectLayout


def _chapter_record(content_hash="new-hash"):
    return {
        "state": "passed", "accepted": True, "score": 91,
        "quality_status": "passed", "content_hash": content_hash,
    }


def _quality_report(project, source_hash):
    layout = ProjectLayout(str(project))
    layout.ensure_chapter_workspace(1)
    path = layout.chapter_quality_json_path(1)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({
            "source_hash": source_hash,
            "scores": {"overall_score": 91, "source_hash": source_hash},
        }, handle, ensure_ascii=False)


def test_stale_report_is_labeled_in_summary_and_markdown(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    _quality_report(project, "old-hash")
    chapters = {"1": _chapter_record()}

    freshness = book_run_quality_freshness(project, chapters)

    assert freshness["status"] == "stale"
    assert freshness["chapters"]["1"]["label"] == "报告过期"
    report = {
        "run_id": "run-1", "task_id": "t", "target": {}, "counts": {},
        "chapters": chapters, "quality_freshness": freshness,
    }
    for number, item in freshness["chapters"].items():
        report["chapters"][number]["quality_freshness_label"] = item["label"]
    markdown = render_report_markdown(report)
    assert "报告过期" in markdown
    assert "| 1 | passed | 是 | 报告过期 |" in markdown


def test_missing_report_is_not_current_passed_evidence(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    freshness = book_run_quality_freshness(project, {"1": _chapter_record()})

    assert freshness["status"] == "incomplete"
    assert freshness["chapters"]["1"]["status"] == "missing"
    assert freshness["chapters"]["1"]["label"] == "当前正文未检"


def test_same_hash_report_is_current(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    _quality_report(project, "new-hash")

    freshness = book_run_quality_freshness(project, {"1": _chapter_record()})

    assert freshness["status"] == "current"
    assert freshness["chapters"]["1"]["status"] == "current"


def test_missing_record_hash_falls_back_to_accepted_state(tmp_path):
    project = tmp_path / "project"
    _quality_report(project, "state-hash")
    store = ChapterStateStore(project)
    store.migrate_existing_chapter(1, fallback_content="正文", task_id="t")
    state = store.load(1)
    state.accepted_hash = "state-hash"
    store._save_next_version(state)

    freshness = book_run_quality_freshness(
        project, {"1": _chapter_record(content_hash="")},
    )

    assert freshness["chapters"]["1"]["status"] == "current"


def test_explicit_unverifiable_recovery_status_is_not_current(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    _quality_report(project, "new-hash")
    path = Path(ProjectLayout(str(project)).chapter_quality_json_path(1))
    data = json.loads(path.read_text(encoding="utf-8"))
    data["report_status"] = "unverifiable_missing_hash"
    path.write_text(json.dumps(data), encoding="utf-8")

    freshness = book_run_quality_freshness(project, {"1": _chapter_record()})

    assert freshness["status"] == "incomplete"
    assert freshness["chapters"]["1"]["status"] == "unverifiable"
