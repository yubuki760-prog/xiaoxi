"""导出计划总章数：跨来源冲突不得让旧 manifest 缩小缺章覆盖。"""
from __future__ import annotations

import json

from core.book_export_planning import load_planned_total
from core.book_export_service import export_project
from core.chapter_state_store import ChapterStateStore


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_cross_source_conflict_uses_maximum_and_warns(tmp_path):
    _write(tmp_path / "system" / "plan_manifest.json", {"values": {"total_chapters": 10}})
    _write(tmp_path / "project_plan.json", {"chapter_count": 20})
    _write(tmp_path / "task_plan.json", {"total_chapters": 30})

    total, warning = load_planned_total(tmp_path)

    assert total == 30
    assert "plan_total_conflict" in warning
    assert "plan_manifest.json=10" in warning
    assert "project_plan.json=20" in warning
    assert "task_plan.json=30" in warning


def test_explicit_total_with_task_conflict_keeps_maximum_and_warning(tmp_path):
    _write(tmp_path / "system" / "plan_manifest.json", {"values": {"total_chapters": 10}})
    _write(tmp_path / "project_plan.json", {
        "chapter_count": 20,
        "tasks": [{"task_id": "a", "total_chapters": 20}, {"task_id": "b", "total_chapters": 30}],
    })

    total, warning = load_planned_total(tmp_path)

    assert total == 30
    assert "multiple_task_totals" in warning
    assert "plan_total_conflict" in warning


def test_same_source_task_conflict_still_refuses_to_guess(tmp_path):
    _write(tmp_path / "system" / "task_plan_state.json", {
        "tasks": [{"task_id": "a", "total_chapters": 20}, {"task_id": "b", "total_chapters": 30}],
    })

    total, warning = load_planned_total(tmp_path)

    assert total is None
    assert "multiple_task_totals" in warning


def test_consistent_sources_keep_one_total_without_warning(tmp_path):
    _write(tmp_path / "system" / "plan_manifest.json", {"values": {"total_chapters": 20}})
    _write(tmp_path / "project_plan.json", {"chapter_count": 20})

    assert load_planned_total(tmp_path) == (20, "")


def _accept_first_chapter(project):
    store = ChapterStateStore(project)
    store.initialize_legacy(1, content="旧稿第一章")
    running = store.start_run(
        1, expected_version=store.load(1).version,
        run_id="run-1", fencing_token="token-1", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="run-1",
        fencing_token="token-1", content="第一章正式正文，内容足够长。",
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run-1",
        fencing_token="token-1", content_hash=candidate.candidate_hash,
        quality_status="passed",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)


def test_export_missing_scope_uses_larger_conflicting_project_plan(tmp_path):
    _accept_first_chapter(tmp_path)
    _write(tmp_path / "system" / "plan_manifest.json", {"values": {"total_chapters": 10}})
    _write(tmp_path / "project_plan.json", {"chapter_count": 20})

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.complete is False
    assert result.manifest["planned_total"] == 20
    assert "plan_total_conflict" in result.manifest["plan_warning"]
    assert {item["chapter"] for item in result.missing} == set(range(2, 21))
