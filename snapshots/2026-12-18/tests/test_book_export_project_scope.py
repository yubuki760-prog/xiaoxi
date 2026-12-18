"""导出项目标题、计划缺章与输入字节序。"""

from __future__ import annotations

import json
from pathlib import Path

from core.book_export_service import export_book
from tests.test_book_export_service import _chapter


def test_export_project_uses_project_title_and_planned_scope(tmp_path: Path) -> None:
    from core.book_export_service import export_project
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "第一章正文")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="r-title", fencing_token="f1",
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="r-title", fencing_token="f1",
        content="第一章正文",
    )
    store.commit_candidate(
        1, expected_version=candidate.version, run_id="r-title", fencing_token="f1",
        content_hash=candidate.candidate_hash, quality_status="passed",
    )
    (tmp_path / "project_plan.json").write_text(
        json.dumps({"title": "卡组时代", "total_chapters": 2}, ensure_ascii=False),
        encoding="utf-8",
    )

    result = export_project(tmp_path, tmp_path / "out", formats=("md",))

    assert result.manifest["book_title"] == "卡组时代"
    assert (tmp_path / "out" / "卡组时代_合订.md").is_file()
    assert result.manifest["expected_chapters"] == [1, 2]
    assert result.complete is False
    assert {"chapter": 2, "reason": "missing_planned_chapter"} in result.missing

def test_bom_input_is_normalized_and_order_is_stable(tmp_path: Path) -> None:
    first = _chapter(2, text="第二章")
    second = _chapter(1, text="\ufeff第一章")
    result = export_book([first, second], tmp_path, formats=("md",))
    text = (tmp_path / "未命名作品_合订.md").read_text(encoding="utf-8")
    assert text.index("第1章") < text.index("第2章")
    assert "\ufeff" not in text
    assert result.exported == [1, 2]
