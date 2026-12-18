"""Word-count reports must not present incomplete chapter scans as complete."""

from __future__ import annotations

from core.word_count_reconciliation import (
    LEVEL_UNAVAILABLE,
    build_reconciliation_report,
    collect_actual_words,
)


def _write_chapter(project_dir, number: int, size: int = 300):
    chapter_dir = project_dir / "02_章节" / f"第{number:03d}章"
    chapter_dir.mkdir(parents=True, exist_ok=True)
    (chapter_dir / f"第{number:03d}章.txt").write_text("甲" * size, encoding="utf-8")


def test_missing_middle_chapter_is_visible_in_report(tmp_path):
    _write_chapter(tmp_path, 1)
    _write_chapter(tmp_path, 3)

    actual = collect_actual_words(str(tmp_path))

    assert int(actual) == 600
    assert actual.missing_chapters == [2]
    report = build_reconciliation_report(1000, actual)
    assert report["level"] == LEVEL_UNAVAILABLE
    assert report["marker"] == "incomplete_chapters"
    assert report["explicit_fallback"] is True
    assert report["deviation_rate"] is None
    assert "第2章" in report["message"]


def test_complete_chapter_sequence_keeps_normal_report(tmp_path):
    _write_chapter(tmp_path, 1)
    _write_chapter(tmp_path, 2)

    actual = collect_actual_words(str(tmp_path))
    report = build_reconciliation_report(650, actual)

    assert actual.missing_chapters == []
    assert report["level"] == "silent"


def test_unexpected_scan_error_returns_explicit_incomplete_result(tmp_path, monkeypatch):
    def boom(_project_dir):
        message = "scan failed"
        raise OSError(message)

    monkeypatch.setattr("core.word_count_reconciliation.last_written_chapter", boom)

    actual = collect_actual_words(str(tmp_path))
    report = build_reconciliation_report(1000, actual)

    assert int(actual) == 0
    assert actual.unreadable_chapters == [0]
    assert report["level"] == LEVEL_UNAVAILABLE
    assert report["marker"] == "incomplete_chapters"


def test_non_finite_target_does_not_raise():
    report = build_reconciliation_report(float("inf"), 100)

    assert report["level"] == LEVEL_UNAVAILABLE
    assert report["explicit_fallback"] is True
