"""Task 14：导出矩阵、用户稿 hash、0 章/部分失败与 Windows 写入错误。"""

from __future__ import annotations

import json
from pathlib import Path

from core.book_export_service import ExportChapter, export_book
from core.chapter_lifecycle import content_sha256


def _chapter(number: int, source="accepted_ai", quality="passed", text="正文") -> ExportChapter:
    return ExportChapter(
        number=number, title=f"标题{number}", content=f"{text}{number}",
        source_status=source, quality_status=quality,
        accepted_hash="accepted-old" if source.startswith("accepted") else "",
        content_hash=content_sha256(f"{text}{number}"),
    )


def test_draft_candidate_and_needs_review_never_export_verified(tmp_path: Path) -> None:
    chapters = [
        _chapter(1), _chapter(2, source="draft", quality="unverified"),
        _chapter(3, source="candidate", quality="passed"),
        _chapter(4, quality="needs_review"), _chapter(5, source="legacy_unverified"),
    ]
    result = export_book(chapters, tmp_path, formats=("md",))
    assert result.exported == [1]
    assert {item["chapter"] for item in result.missing} == {2, 3, 4, 5}
    assert result.success is True and result.complete is False


def test_unverified_mode_exports_user_hash_without_accepted_overwrite(tmp_path: Path) -> None:
    user_text = "用户手改后的当前正文"
    chapters = [
        _chapter(1),
        ExportChapter(
            2, "用户章", user_text, "locally_modified", "unverified",
            accepted_hash="old-accepted", content_hash=content_sha256(user_text),
        ),
        _chapter(3, source="legacy_unverified"),
    ]
    result = export_book(chapters, tmp_path, include_unverified=True, formats=("txt",))
    assert result.exported == [1, 2, 3]
    states = {item["chapter"]: item for item in result.manifest["chapters"]}
    assert states[2]["current_content_sha256"] == content_sha256(user_text)
    assert states[2]["accepted_hash"] == "old-accepted"
    combined = (tmp_path / "未命名作品_合订.txt").read_text(encoding="utf-8")
    assert user_text in combined and "未经新质量验收" in combined


def test_zero_chapters_is_failure_and_does_not_create_book(tmp_path: Path) -> None:
    result = export_book([_chapter(1, source="candidate")], tmp_path)
    assert result.success is False and result.complete is False
    assert not list(tmp_path.glob("*_合订.*"))
    assert (tmp_path / "export_manifest.json").exists()


def test_hash_mismatch_and_partial_write_failure_are_explicit(tmp_path: Path) -> None:
    bad_hash = _chapter(1)
    bad_hash.content_hash = "not-current"
    good = _chapter(2)

    def failing_writer(path: Path, content: str):
        if path.suffix == ".md":
            return False, "Windows sharing violation"
        path.write_text(content, encoding="utf-8")
        return True, str(path)

    result = export_book([bad_hash, good], tmp_path, formats=("md", "txt"), writer=failing_writer)
    assert result.exported == [2]
    assert any(item["chapter"] == 1 and item["error"] == "content_hash_mismatch" for item in result.failed)
    assert any("sharing violation" in item["error"] for item in result.failed)
    assert result.success is False and result.complete is False


def test_manifest_write_failure_makes_export_unsuccessful(tmp_path: Path, monkeypatch) -> None:
    import core.book_export_service as module

    original_write = module._write

    def fail_manifest(path, content, result, writer):
        if path.name.startswith("export_manifest"):
            failing_writer = lambda *_args: (False, "manifest locked")
            return original_write(path, content, result, failing_writer)
        return original_write(path, content, result, writer)

    monkeypatch.setattr(module, "_write", fail_manifest)
    result = export_book([_chapter(1)], tmp_path, formats=("md",))
    assert result.success is False
    assert any(item.get("error") == "manifest locked" for item in result.failed)


def test_export_project_loads_real_accepted_and_legacy_states(tmp_path: Path) -> None:
    from core.book_export_service import export_project
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    store.initialize_legacy(1, "旧第一版")
    running = store.start_run(
        1, expected_version=store.load(1).version, run_id="r1",
        fencing_token="f1", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="r1",
        fencing_token="f1", content="已验收第一章",
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="r1",
        fencing_token="f1", content_hash=candidate.candidate_hash, quality_status="passed",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    store.initialize_legacy(2, "旧项目第二章")

    verified_dir = tmp_path / "verified"
    verified = export_project(tmp_path, verified_dir, formats=("md",))
    assert verified.exported == [1]
    assert verified.complete is False and verified.success is True
    assert any(item["chapter"] == 2 for item in verified.missing)

    unverified_dir = tmp_path / "all"
    all_chapters = export_project(
        tmp_path, unverified_dir, include_unverified=True, formats=("txt",),
    )
    assert all_chapters.exported == [1, 2]
    assert all_chapters.complete is True
    assert all_chapters.manifest["chapters"][1]["source_status"] == "legacy_unverified"


def test_export_manifest_records_derived_stale_and_repeat_export_preserves_old(tmp_path: Path) -> None:
    chapter = _chapter(1)
    chapter.state_version = 7
    chapter.projection_hash = "new-accepted"
    chapter.derived_projection_status = "stale"
    chapter.derived_revision = 2
    first = export_book([chapter], tmp_path, formats=("md",))
    record = first.manifest["chapters"][0]
    assert record["derived_projection_status"] == "stale"
    assert record["derived_revision"] == 2
    assert record["state_version"] == 7
    assert record["source_matches_accepted"] is False
    second = export_book([chapter], tmp_path, formats=("md",))
    assert second.manifest.get("previous_manifest_preserved")
    history = list((tmp_path / "manifest_history").glob("*.json"))
    assert len(history) == 1
    assert (tmp_path / "export_manifest.json").exists()


def test_export_project_marks_only_export_projection_current(tmp_path: Path) -> None:
    from core.book_export_service import export_project
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "旧第一版")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="r1", fencing_token="f1", lease_seconds=600,
    )
    first = store.write_candidate(
        1, expected_version=running.version, run_id="r1", fencing_token="f1", content="第一版",
    )
    accepted1 = store.commit_candidate(
        1, expected_version=first.version, run_id="r1", fencing_token="f1",
        content_hash=first.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted1.accepted_hash)
    running = store.start_run(
        1, expected_version=store.load(1).version, run_id="r2", fencing_token="f2", lease_seconds=600,
    )
    second = store.write_candidate(
        1, expected_version=running.version, run_id="r2", fencing_token="f2", content="第二版",
    )
    accepted2 = store.commit_candidate(
        1, expected_version=second.version, run_id="r2", fencing_token="f2",
        content_hash=second.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted2.accepted_hash)

    output = tmp_path / "export"
    result = export_project(tmp_path, output, formats=("md",))
    assert result.success is True and result.exported == [1]
    state = store.load(1)
    statuses = {item["target"]: item["status"] for item in state.derived_invalidations}
    assert statuses["export"] == "current"
    assert statuses["summary"] != "current"
    assert statuses["audit"] != "current"
    assert state.derived_projection_status == "partial"
    record = result.manifest["chapters"][0]
    assert record["derived_projection_status"] == "partial"
    assert record["state_version"] == state.version
    assert result.manifest["projection_receipts"][0]["status"] == "current"
    manifest_path = output / "export_manifest.json"
    assert manifest_path.exists()
    on_disk = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert on_disk["projection_receipts"][0]["status"] == "current"
    assert on_disk["chapters"][0]["state_version"] == state.version
    assert "coverage_scope" in on_disk and "word_count_reconciliation" in on_disk


def test_bom_input_is_normalized_and_order_is_stable(tmp_path: Path) -> None:
    first = _chapter(2, text="第二章")
    second = _chapter(1, text="\ufeff第一章")
    result = export_book([first, second], tmp_path, formats=("md",))
    text = (tmp_path / "未命名作品_合订.md").read_text(encoding="utf-8")
    assert text.index("第1章") < text.index("第2章")
    assert "\ufeff" not in text
    assert result.exported == [1, 2]
