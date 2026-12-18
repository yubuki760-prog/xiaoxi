"""Task15 复审修复：登记章覆盖、候选回退与导出标题路径安全。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.book_export_service import (
    ExportChapter,
    ExportResult,
    _export_format,
    export_book,
    export_project,
    load_export_chapters,
)
from core.book_final_audit import run_project_audit
from core.chapter_state_store import ChapterStateStore
from core.project_layout import ProjectLayout


def _accept_chapter(project: Path, number: int, content: str):
    store = ChapterStateStore(project)
    store.initialize_legacy(number, content=f"旧稿{number}")
    running = store.start_run(
        number, expected_version=store.load(number).version,
        run_id=f"run-{number}", fencing_token=f"token-{number}", lease_seconds=600,
    )
    candidate = store.write_candidate(
        number, expected_version=running.version, run_id=f"run-{number}",
        fencing_token=f"token-{number}", content=content,
    )
    accepted = store.commit_candidate(
        number, expected_version=candidate.version, run_id=f"run-{number}",
        fencing_token=f"token-{number}", content_hash=candidate.candidate_hash,
        quality_status="passed",
    )
    store.install_projections(number, content_hash=accepted.accepted_hash)
    return store, accepted


def _two_accepted_chapters(project: Path) -> None:
    _accept_chapter(project, 1, "第一章正式正文，内容足够长。")
    _accept_chapter(project, 2, "第二章候选中的正式正文，内容也足够长。")


def _delete_second_body_projection(project: Path) -> None:
    layout = ProjectLayout(str(project))
    Path(layout.chapter_text_path(2)).unlink()


def test_export_uses_accepted_candidate_when_body_projection_missing(tmp_path: Path) -> None:
    _two_accepted_chapters(tmp_path)
    _delete_second_body_projection(tmp_path)

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.success is True
    assert result.complete is True
    assert result.exported == [1, 2]
    assert result.missing == [] and result.failed == []
    chapter2 = result.manifest["chapters"][1]
    assert chapter2["chapter"] == 2
    assert chapter2["source_status"] == "accepted_ai"
    assert chapter2["accepted_hash"] == chapter2["current_content_sha256"]
    combined = (tmp_path / "export" / "未命名作品_合订.md").read_text(encoding="utf-8")
    assert "第二章候选中的正式正文" in combined


def test_audit_does_not_count_candidate_as_formal_full_book_coverage(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    store = ChapterStateStore(tmp_path)
    store.initialize_legacy(2, content="第二章尚未正式放行的旧草稿。")
    state = store.load(2)
    running = store.start_run(
        2, expected_version=state.version, run_id="rewrite",
        fencing_token="rewrite-token", lease_seconds=600,
    )
    store.write_candidate(
        2, expected_version=running.version, run_id="rewrite",
        fencing_token="rewrite-token", content="第二章被拒绝的候选正文。",
    )

    result = run_project_audit(tmp_path)

    chapters = result.checks["chapters"]
    assert chapters["chapters_checked"] == 2
    assert chapters["formal_chapters_checked"] == 1
    assert [row["chapter"] for row in chapters["audited_unaccepted"]] == [2]
    assert chapters["checked"] is False
    assert any(item["chapter"] == 2 and item["reason"] == "uncommitted_source"
               for item in chapters["missing"])
    assert result.checked is False


def test_export_and_context_use_old_accepted_during_unfinished_rewrite(tmp_path: Path) -> None:
    _two_accepted_chapters(tmp_path)
    store = ChapterStateStore(tmp_path)
    state = store.load(2)
    running = store.start_run(
        2, expected_version=state.version, run_id="rewrite",
        fencing_token="rewrite-token", lease_seconds=600,
    )
    store.write_candidate(
        2, expected_version=running.version, run_id="rewrite",
        fencing_token="rewrite-token", content="第二章被拒绝的新候选。",
    )

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.exported == [1, 2]
    chapter2 = next(item for item in result.manifest["chapters"] if item["chapter"] == 2)
    assert chapter2["current_content_sha256"] == state.accepted_hash
    from core.context_builder import ContextBuilder

    context = {"last_chapter_ending": ""}
    builder = ContextBuilder.__new__(ContextBuilder)
    builder._log = lambda *args, **kwargs: None
    builder._cbc_last_chapter_ending(3, str(tmp_path), context)
    assert "第二章候选中的正式正文" in context["last_chapter_ending"]
    assert "被拒绝的新候选" not in context["last_chapter_ending"]


def test_audit_rewrite_candidate_keeps_old_accepted_as_formal_coverage(tmp_path: Path) -> None:
    _two_accepted_chapters(tmp_path)
    store = ChapterStateStore(tmp_path)
    state = store.load(2)
    running = store.start_run(
        2, expected_version=state.version, run_id="rewrite",
        fencing_token="rewrite-token", lease_seconds=600,
    )
    store.write_candidate(
        2, expected_version=running.version, run_id="rewrite",
        fencing_token="rewrite-token", content="第二章被拒绝的新候选。",
    )

    result = run_project_audit(tmp_path)

    chapters = result.checks["chapters"]
    assert chapters["formal_chapters_checked"] == 2
    assert chapters["audited_unaccepted"] == []
    assert chapters["checked"] is True


def test_audit_reports_planned_unwritten_chapters_without_counting_them_as_audited(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    (tmp_path / "system").mkdir(exist_ok=True)
    (tmp_path / "system" / "plan_manifest.json").write_text(
        '{"values": {"total_chapters": 30}}', encoding="utf-8",
    )

    result = run_project_audit(tmp_path)

    chapters = result.checks["chapters"]
    assert chapters["coverage_scope"] == "planned_total"
    assert chapters["planned_total"] == 30
    assert chapters["chapters_checked"] == 1
    assert chapters["formal_chapters_checked"] == 1
    assert {item["chapter"] for item in chapters["missing"]} == set(range(2, 31))
    assert all(item["reason"] == "missing_planned_chapter" for item in chapters["missing"])
    assert chapters["checked"] is False and result.checked is False
    assert not (tmp_path / "02_章节" / "第002章").exists()


def test_audit_loader_keeps_missing_projection_chapter_in_scope(tmp_path: Path) -> None:
    _two_accepted_chapters(tmp_path)
    _delete_second_body_projection(tmp_path)

    result = run_project_audit(tmp_path)

    chapters = result.checks["chapters"]
    assert chapters["checked"] is True
    assert chapters["chapters_checked"] == 2
    assert chapters["missing"] == [] and chapters["failed"] == []


def test_missing_accepted_candidate_is_failed_not_false_complete(tmp_path: Path) -> None:
    store, accepted2 = _accept_chapter(tmp_path, 2, "第二章正式正文，候选随后丢失。")
    _accept_chapter(tmp_path, 1, "第一章正式正文，仍然可以导出。")
    _delete_second_body_projection(tmp_path)
    store.candidate_path(2, accepted2.accepted_hash).unlink()

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert 2 not in result.exported
    assert any(item["chapter"] == 2 and item.get("error") for item in result.failed)
    assert result.success is False and result.complete is False


def test_unregistered_middle_chapter_is_missing_but_planned_trailing_dirs_are_ignored(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    _accept_chapter(tmp_path, 3, "第三章正式正文，内容足够长。")
    planned = tmp_path / "02_章节" / "第040章"
    planned.mkdir(parents=True)
    (planned / "chapter_040.txt").write_text("只是大纲，不是正文", encoding="utf-8")

    chapters, problems = load_export_chapters(tmp_path)

    assert [chapter.number for chapter in chapters] == [1, 3]
    assert any(item["chapter"] == 2 and item["reason"] == "missing_state_and_body"
               for item in problems)
    assert all(item["chapter"] != 40 for item in problems)
    assert not (tmp_path / "02_章节" / "第002章").exists()
    assert not (tmp_path / "02_章节" / "第004章").exists()


def test_quarantined_state_marks_incomplete_and_other_chapter_still_exports(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    _accept_chapter(tmp_path, 2, "第二章正式正文，内容足够长。")
    ChapterStateStore(tmp_path).state_path(2).write_text("{broken-json", encoding="utf-8")

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.exported == [1]
    assert any(item["chapter"] == 2 and item["reason"] == "state_quarantined"
               for item in result.missing)
    assert result.success is True and result.complete is False

    _delete_second_body_projection(tmp_path)
    second = export_project(tmp_path, tmp_path / "export2", formats=("md",))
    assert second.exported == [1]
    assert any(item["chapter"] == 2 and item["reason"] == "state_quarantined"
               for item in second.missing)
    assert second.complete is False


def test_invalid_state_is_chapter_failure_not_uncaught_abort(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    _accept_chapter(tmp_path, 2, "第二章正式正文，内容足够长。")
    ChapterStateStore(tmp_path).state_path(2).write_text(
        '{"chapter_num": 2, "source_status": "bad_source"}', encoding="utf-8",
    )

    try:
        result = export_project(tmp_path, tmp_path / "export", formats=("md",))
    except Exception as exc:  # noqa: BLE001 - 转成明确断言，记录真实异常
        pytest.fail(f"单章非法状态不应中止整次导出：{type(exc).__name__}: {exc}")

    assert any(item["chapter"] == 2 and item.get("error") for item in result.failed)
    assert result.success is False and result.complete is False


def test_malformed_chapter_directory_does_not_expand_export_range(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    malformed = tmp_path / "02_章节" / "第+999章" / "system"
    malformed.mkdir(parents=True)
    (malformed / "state.json").write_text("{}", encoding="utf-8")
    temporary = tmp_path / "02_章节" / "第100章" / "system"
    temporary.mkdir(parents=True)
    (temporary / "state.json.tmp").write_text("{}", encoding="utf-8")

    chapters, problems = load_export_chapters(tmp_path)

    assert [chapter.number for chapter in chapters] == [1]
    assert not any(item["chapter"] == 999 for item in problems)
    assert not any(item["chapter"] == 100 for item in problems)


def test_planned_total_marks_unwritten_chapters_missing_without_creating_dirs(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    (tmp_path / "system").mkdir(exist_ok=True)
    (tmp_path / "system" / "plan_manifest.json").write_text(
        '{"values": {"total_chapters": 30}, "revision": 1}', encoding="utf-8",
    )

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.exported == [1]
    assert result.complete is False
    assert result.manifest["coverage_scope"] == "planned_total"
    assert result.manifest["planned_total"] == 30
    assert {item["chapter"] for item in result.missing} == set(range(2, 31))
    assert all(item["reason"] == "missing_planned_chapter" for item in result.missing)
    assert not (tmp_path / "02_章节" / "第002章").exists()


def test_project_plan_chapter_count_is_used_when_manifest_absent(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    (tmp_path / "project_plan.json").write_text(
        '{"chapter_count": 3}', encoding="utf-8",
    )

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.complete is False
    assert {item["chapter"] for item in result.missing} == {2, 3}
    assert result.manifest["planned_total"] == 3


def test_real_task_plan_state_list_supplies_total_when_unambiguous(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    (tmp_path / "system").mkdir(exist_ok=True)
    (tmp_path / "system" / "task_plan_state.json").write_text(
        '{"tasks": [{"task_id": "t1", "total_chapters": 30}]}', encoding="utf-8",
    )

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.complete is False
    assert result.manifest["coverage_scope"] == "planned_total"
    assert result.manifest["planned_total"] == 30
    assert {item["chapter"] for item in result.missing} == set(range(2, 31))


def test_conflicting_task_plan_totals_do_not_guess_full_book_scope(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    (tmp_path / "system").mkdir(exist_ok=True)
    (tmp_path / "system" / "task_plan_state.json").write_text(
        '{"tasks": [{"task_id": "t1", "total_chapters": 30},'
        ' {"task_id": "t2", "total_chapters": 5}]}', encoding="utf-8",
    )

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.manifest["coverage_scope"] == "discovered"
    assert result.manifest["planned_total"] is None
    assert "multiple_task_totals" in result.manifest["plan_warning"]


def test_unreliable_or_absent_plan_is_explicit_discovered_scope(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.complete is True
    assert result.manifest["coverage_scope"] == "discovered"
    assert result.manifest["planned_total"] is None


def test_invalid_plan_does_not_fabricate_30_missing_chapters(tmp_path: Path) -> None:
    _accept_chapter(tmp_path, 1, "第一章正式正文，内容足够长。")
    (tmp_path / "project_plan.json").write_text("{broken", encoding="utf-8")

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.complete is True
    assert result.manifest["coverage_scope"] == "discovered"
    assert result.manifest["plan_warning"]


def test_legacy_project_without_state_still_loads_existing_bodies(tmp_path: Path) -> None:
    for number in (1, 2):
        body = tmp_path / "02_章节" / f"第{number:03d}章" / "正文.md"
        body.parent.mkdir(parents=True)
        body.write_text(f"旧项目第{number}章正文，内容足够长。", encoding="utf-8")

    result = export_project(
        tmp_path, tmp_path / "export", include_unverified=True, formats=("txt",),
    )

    assert result.exported == [1, 2]
    assert result.success is True and result.complete is True
    assert result.missing == [] and result.failed == []
    assert not list((tmp_path / "02_章节").glob("第*章/system/state.json"))


def _valid_chapter() -> ExportChapter:
    from core.chapter_lifecycle import content_sha256

    content = "用于标题安全测试的正文。"
    return ExportChapter(
        number=1, title="第一章", content=content, source_status="accepted_ai",
        quality_status="passed", accepted_hash=content_sha256(content),
        content_hash=content_sha256(content),
    )


def test_book_title_with_path_traversal_or_absolute_path_cannot_escape_output(tmp_path: Path) -> None:
    titles = ["../escape", str(tmp_path / "absolute_escape")]
    for index, title in enumerate(titles):
        out = tmp_path / f"out{index}"
        result = export_book([_valid_chapter()], out, formats=("md",), book_title=title)

        assert result.success is True
        assert not (tmp_path / "escape_合订.md").exists()
        assert not (tmp_path / "absolute_escape_合订.md").exists()
        for output in result.output_paths:
            path = Path(output).resolve()
            assert path.parent == out.resolve()
            assert "/" not in path.name and "\\" not in path.name
        assert list(out.glob("*_合订.md"))


def test_format_sink_also_sanitizes_title_and_confines_output(tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = ExportResult(success=False, complete=False)

    _export_format("md", out, "../sink_escape", ["正文"], result, None)

    assert result.failed == []
    written = Path(result.output_paths[-1]).resolve()
    assert written.parent == out.resolve()
    assert written.name == ".._sink_escape_合订.md"
    assert not (tmp_path / "sink_escape_合订.md").exists()


@pytest.mark.parametrize("title", ["", "   "])
def test_empty_book_title_falls_back_to_unnamed_work(tmp_path: Path, title: str) -> None:
    out = tmp_path / "export"

    result = export_book([_valid_chapter()], out, formats=("md",), book_title=title)

    assert result.success is True
    assert result.manifest["book_title"] == "未命名作品"
    assert (out / "未命名作品_合订.md").is_file()
