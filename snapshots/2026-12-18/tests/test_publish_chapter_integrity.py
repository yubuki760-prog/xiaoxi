"""长篇发布前的章节顺序与完整性回归。"""
from __future__ import annotations

import json
from pathlib import Path

from core.cover_generation_job import CoverGenerationJob
from core.post_generation_publish_summary import (
    build_post_generation_publish_summary,
    validate_summary_ready_for_upload,
)
from plugins.novel_platform_publish_plugin import NovelPlatformPublishPlugin


def _write_chapter(directory, number: int, title: str | None = None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    name = f"第{number:03d}章_{title or '测试'}.txt"
    (directory / name).write_text(
        f"第{number}章 {title or '测试'}\n" + f"第{number}段正文内容。" * 20,
        encoding="utf-8",
    )


def test_discovered_indexes_follow_sorted_chapter_paths(tmp_path):
    plugin = NovelPlatformPublishPlugin()
    content_dir = tmp_path / "04_正文"
    for number, title in [(1, "起"), (10, "后"), (2, "承")]:
        content_dir.mkdir(parents=True, exist_ok=True)
        (content_dir / f"第{number}章_{title}.txt").write_text(
            f"第{number}章 {title}\n" + "正文内容。" * 20, encoding="utf-8"
        )

    chapters = plugin._discover_chapters(tmp_path)

    assert [chapter["path"].name.split("_")[0] for chapter in chapters] == ["第1章", "第2章", "第10章"]
    assert [chapter["index"] for chapter in chapters] == [1, 2, 3]


def test_ready_gate_rejects_duplicate_and_nonpositive_indexes(tmp_path):
    chapters = [
        {"index": 1, "title": "第一章 起", "content": "正文" * 100, "word_count": 200},
        {"index": 1, "title": "第一章 重", "content": "正文" * 100, "word_count": 200},
    ]
    summary = build_post_generation_publish_summary("测试书", chapters, {})

    readiness = validate_summary_ready_for_upload(summary)

    assert readiness["ready"] is False
    assert "duplicate_chapter_index" in readiness["warnings"]


def test_ready_gate_rejects_empty_content_and_negative_words():
    chapters = [
        {"index": 1, "title": "第一章 起", "content": "正文" * 100, "word_count": 200},
        {"index": 2, "title": "第二章 空", "content": "  ", "word_count": -5},
    ]
    summary = build_post_generation_publish_summary("测试书", chapters, {})

    readiness = validate_summary_ready_for_upload(summary)

    assert readiness["ready"] is False
    assert "empty_chapter_content" in readiness["warnings"]
    assert "invalid_chapter_word_count" in readiness["warnings"]


def test_release_queue_keeps_duplicates_visible_for_diagnosis():
    chapters = [
        {"index": 1, "title": "一", "content": "正文", "word_count": 10},
        {"index": 1, "title": "重复", "content": "正文", "word_count": 10},
    ]
    summary = build_post_generation_publish_summary("测试书", chapters, {})
    queue_data = summary.release_queue.to_dict()

    assert queue_data["total_chapters"] == 2
    assert queue_data["batches"][0]["chapter_indexes"] == [1, 1]
    assert json.dumps(queue_data, ensure_ascii=False)


def test_cover_generation_requires_existing_nonempty_file(tmp_path):
    missing = tmp_path / "missing.png"

    def generate(prompt, stem, size):
        assert "测试书" in prompt
        assert stem == str(tmp_path / "cover")
        assert size == "portrait_4_3"
        return {"success": True, "path": str(missing)}

    job = CoverGenerationJob(
        book_title="测试书",
        setting_ledger={},
        output_stem=str(tmp_path / "cover"),
        image_generator=generate,
    )

    result = job.run()

    assert result.success is False
    assert result.status == "failed"
    assert "不存在或不是有效文件" in result.error


def test_cover_generation_accepts_real_image_file(tmp_path):
    image = tmp_path / "cover.png"
    image.write_bytes(b"fake-image-bytes-for-path-contract")

    def generate(prompt, stem, size):
        assert prompt
        assert stem
        assert size
        return {"success": True, "path": str(image)}

    job = CoverGenerationJob(
        book_title="测试书",
        setting_ledger={},
        output_stem=str(tmp_path / "cover"),
        image_generator=generate,
    )

    result = job.run()

    assert result.success is True
    assert result.image_path == str(image)


def test_plugin_marks_invalid_explicit_cover_path(tmp_path):
    plugin = NovelPlatformPublishPlugin()
    content_dir = tmp_path / "04_正文"
    content_dir.mkdir(parents=True)
    for number in (1, 2):
        (content_dir / f"{number:02d}_章节.txt").write_text(
            f"第{number}章 测试\n测试书与星门设定。" + "正文内容。" * 40,
            encoding="utf-8",
        )

    result = plugin.prepare_long_form_publish_package({
        "project_dir": str(tmp_path),
        "book_title": "测试书",
        "setting_ledger": {"setting_cards": [{"name": "星门", "summary": "测试书星门"}]},
        "cover_image_path": str(tmp_path / "missing-cover.png"),
    })

    assert result["success"] is True
    assert result["cover_job"]["success"] is False
    assert "指定的封面文件不存在" in result["cover_job"]["error"]
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    assert manifest["cover_job"]["status"] == "failed"
