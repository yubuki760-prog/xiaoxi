"""导出格式与章节身份边界回归：空格式、大小写、重复和非法章号。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.book_export_service import ExportChapter, export_book
from core.chapter_lifecycle import content_sha256


def _chapter(number: int, text: str = "正文") -> ExportChapter:
    content = f"{text}{number}"
    return ExportChapter(
        number=number, title=f"标题{number}", content=content,
        source_status="accepted_ai", quality_status="passed", accepted_hash="h",
        content_hash=content_sha256(content),
    )


def test_empty_formats_is_failure_and_uppercase_is_normalized(tmp_path: Path) -> None:
    empty = export_book([_chapter(1)], tmp_path / "empty", formats=())
    assert empty.success is False and empty.complete is False
    assert any(item.get("error") == "no_export_format" for item in empty.failed)
    assert empty.output_paths == []

    upper = export_book([_chapter(1)], tmp_path / "upper", formats=(" TXT ", "txt"))
    assert upper.success is True and upper.complete is True and upper.failed == []
    assert any(path.endswith("_合订.txt") for path in upper.output_paths)


@pytest.mark.parametrize("number", [0, -2, True, 1.5, "1"])
def test_invalid_chapter_identity_rejected_before_side_effects(tmp_path, number):
    chapter = _chapter(1)
    chapter.number = number
    out = tmp_path / "invalid"
    result = export_book([chapter], out)
    assert result.success is False and result.complete is False
    assert any(item.get("error") == "invalid_chapter_number" for item in result.failed)
    assert not out.exists()


def test_duplicate_input_and_expected_chapter_numbers_rejected(tmp_path):
    duplicate = export_book([_chapter(1, "A"), _chapter(1, "B")], tmp_path / "dup-input")
    assert duplicate.success is False and duplicate.complete is False
    assert any(item.get("error") == "duplicate_chapter_input" for item in duplicate.failed)
    assert not (tmp_path / "dup-input").exists()

    expected = export_book(
        [_chapter(1)], tmp_path / "dup-expected", expected_chapters=[1, 1],
    )
    assert expected.success is False and expected.complete is False
    assert any(item.get("error") == "duplicate_expected_chapter" for item in expected.failed)
    assert not (tmp_path / "dup-expected").exists()
