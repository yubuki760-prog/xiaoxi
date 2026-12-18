"""独立 book.export 必须识别 BookRun 留下的 S1 次级产出，而不是误报 candidate。"""
from __future__ import annotations

import json

from core.book_export_service import eligibility, load_export_chapters


def test_secondary_prose_artifact_is_loaded_as_s1(tmp_path):
    project = tmp_path / "project"
    system = project / "02_章节/第001章/system"
    system.mkdir(parents=True)
    (system / "state.json").write_text(json.dumps({
        "chapter_num": 1, "source_status": "candidate", "quality_status": "generating",
    }), encoding="utf-8")
    directory = project / "02_章节/第001章"
    (directory / "次级产出_正文.md").write_text("【次级产出·正文】\n第一章 S1 正文", encoding="utf-8")

    chapters, problems = load_export_chapters(project)

    assert problems == []
    assert len(chapters) == 1
    chapter = chapters[0]
    assert chapter.source_status == "secondary_prose"
    assert "第一章 S1 正文" in chapter.content
    allowed, reason = eligibility(chapter, mode="strict_formal")
    assert allowed is False
    assert reason == "state_secondary_prose"


def test_locally_modified_content_is_not_replaced_by_stale_s1(tmp_path):
    project = tmp_path / "project"
    system = project / "02_章节/第001章/system"
    system.mkdir(parents=True)
    (system / "state.json").write_text(json.dumps({
        "chapter_num": 1, "source_status": "locally_modified", "quality_status": "unverified",
    }), encoding="utf-8")
    directory = project / "02_章节/第001章"
    (directory / "正文.md").write_text("用户修改后的正式正文", encoding="utf-8")
    (directory / "次级产出_正文.md").write_text("旧 S1 内容", encoding="utf-8")

    chapters, problems = load_export_chapters(project)

    assert problems == []
    assert chapters[0].source_status == "locally_modified"
    assert chapters[0].content == "用户修改后的正式正文"
