"""合订导出不得重复添加章号，也不得删掉正文真正的章节标题。"""

from pathlib import Path

from core.book_export_service import ExportChapter, export_book


def _chapter(title: str, content: str) -> ExportChapter:
    return ExportChapter(
        number=3, title=title, content=content,
        source_status="accepted_ai", quality_status="passed",
    )


def _export(tmp_path: Path, chapter: ExportChapter) -> str:
    export_book([chapter], tmp_path, formats=("md",), write_manifest=False)
    return (tmp_path / "未命名作品_合订.md").read_text(encoding="utf-8")


def test_title_already_contains_chapter_number_is_not_prefixed_again(tmp_path):
    text = _export(tmp_path, _chapter("第3章 公开赛上的重伤", "正文第一段。"))

    assert "第3章 第3章" not in text
    assert text.count("公开赛上的重伤") == 1


def test_content_first_chapter_heading_is_not_duplicated(tmp_path):
    chapter = _chapter("公开赛上的重伤", "第003章 公开赛上的重伤\n\n正文第一段。")

    text = _export(tmp_path, chapter)

    assert text.count("第3章 公开赛上的重伤") == 1
    assert "第003章 公开赛上的重伤" not in text
    assert "正文第一段。" in text


def test_content_h1_with_different_title_preserves_body_heading(tmp_path):
    chapter = _chapter("第三章", "# 另一幕标题\n\n正文第一段。")

    text = _export(tmp_path, chapter)

    assert "第3章 第三章" in text
    assert "# 另一幕标题" in text


def test_s1_status_wrapper_then_h1_leaves_only_one_chapter_heading(tmp_path):
    chapter = _chapter("", "【次级产出·正文】\n# 第003章 公开赛上的重伤\n\n正文第一段。")

    text = _export(tmp_path, chapter)

    assert text.count("第3章 公开赛上的重伤") == 1
    assert text.count("第003章 公开赛上的重伤") == 0
    assert "【次级产出·正文】\n#" not in text
    assert "正文第一段。" in text


def test_single_line_body_without_heading_separator_is_not_deleted(tmp_path):
    chapter = _chapter("", "第3章正文")

    text = _export(tmp_path, chapter)

    assert "第3章正文" in text
    assert "正文" in text
