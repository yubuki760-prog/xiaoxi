"""P391: corrupt revelation plans must not distort chapter directives.

Malformed chapter values or non-list revelation collections can crash directive
assembly and reader-knowledge snapshots.  Valid exact/range semantics and
deduplication are preserved.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from core.lore_revelation_manager import LoreRevelationManager


@pytest.fixture
def manager(tmp_path: Path) -> LoreRevelationManager:
    return LoreRevelationManager(str(tmp_path))


def test_directives_skip_bad_rows_and_chapter_types(manager: LoreRevelationManager) -> None:
    plan = {
        "surface_revelations": [
            None,
            7,
            {"chapter": "2", "content": "字符串章节不应命中"},
            {"chapter": 2, "content": "精确揭露", "hint": "对话"},
            {"chapter_from": "1", "chapter_to": "3", "content": "坏区间"},
            {"chapter_from": 1, "chapter_to": 3, "content": "区间揭露"},
            {"chapter_from": 3, "chapter_to": 1, "content": "反向区间"},
        ],
        "deep_revelations": None,
        "writing_revelations": "bad",
        "core_constraints": [None, "主角必须主动"],
        "forbidden_always": None,
    }
    directives = manager._lr_revelation_directives(plan, 2)
    joined = "\n".join(directives)
    assert "精确揭露" in joined
    assert "区间揭露" in joined
    assert "字符串章节" not in joined
    assert "坏区间" not in joined
    assert "反向区间" not in joined


def test_constraints_bad_collections(manager: LoreRevelationManager) -> None:
    directives: list[str] = []
    manager._lr_add_constraints({"core_constraints": None, "forbidden_always": 7}, directives)
    assert directives == []
    manager._lr_add_constraints({"core_constraints": ["约束"], "forbidden_always": ["禁令"]}, directives)
    assert len(directives) == 2


def test_delay_and_accelerate_bad_chapter_values(manager: LoreRevelationManager) -> None:
    plan = {
        "total_chapters": 10,
        "surface_revelations": [
            {"chapter": 2, "content": "before"},
            {"chapter": 5, "content": "move"},
            {"chapter": None, "content": "bad"},
            {"chapter": "7", "content": "string"},
        ],
    }
    manager._delay_revelations(plan, after_chapter=3, delay=2)
    chapters = [item.get("chapter") for item in plan["surface_revelations"]]
    assert chapters[0] == 2
    assert chapters[1] == 7
    assert chapters[2] is None
    assert chapters[3] == "7"

    manager._accelerate_revelations(plan, after_chapter=3, advance=1)
    assert plan["surface_revelations"][1]["chapter"] == 6


def test_reader_snapshot_bad_rows(manager: LoreRevelationManager) -> None:
    plan = {
        "total_chapters": 20,
        "foundational_revelations": None,
        "surface_revelations": [
            None,
            {"chapter": "bad", "content": "坏单点"},
            {"chapter": 2, "content": "已知"},
            {"chapter_from": "1", "chapter_to": "4", "content": "坏区间"},
            {"chapter_from": 1, "chapter_to": 4, "content": "区间已知"},
        ],
        "deep_revelations": "bad",
    }
    cast(Any, manager)._load_plan = lambda: plan
    snapshot = manager.get_reader_knowledge_snapshot(3)
    contents = [item["content"] for item in snapshot["established"]]
    assert "已知" in contents
    assert "区间已知" in contents
    assert "坏单点" not in contents
    assert "坏区间" not in contents
    assert snapshot["estimated_count"] == len(contents)
    assert snapshot["is_opening_phase"] is True


def test_distribute_revelations_bad_total(manager: LoreRevelationManager) -> None:
    assert manager._distribute_revelations(["a"], 0, "x") == []
    assert manager._distribute_revelations(["a"], cast(Any, None), "x") == []
    result = manager._distribute_revelations([None, {"name": "甲"}], 10, "surface")
    assert len(result) == 2
    assert all(1 <= item["chapter"] <= 10 for item in result)
