"""全书候选必须区分计划记录、缺失数据、正文事实与作者裁定。"""
from core.book_narrative_candidates import (
    character_arc_candidates,
    cross_chapter_fact_candidates,
)


def _entry(chapter, character, change):
    return {
        "chapter_num": chapter, "characters": [character],
        "state_changes": {character: change}, "summary": "",
    }


def test_no_planned_change_after_threshold_is_review_candidate():
    result = character_arc_candidates(
        [_entry(2, "林夏", "决定离开")], current_chapter=10,
    )
    assert result["status"] == "evaluated"
    assert len(result["candidates"]) == 1
    item = result["candidates"][0]
    assert item["status"] == "candidate" and item["requires_review"] is True
    assert item["chapters_since_planned_change"] == 8
    assert result["verified_facts"] == []
    assert result["literary_quality_verified"] is False


def test_recent_change_is_not_flagged():
    result = character_arc_candidates(
        [_entry(8, "林夏", "开始信任同伴")], current_chapter=10,
    )
    assert result["candidates"] == []


def test_missing_trajectory_is_not_empty_pass():
    result = character_arc_candidates(None, current_chapter=10)
    assert result["status"] == "not_evaluated"
    assert result["candidates"] == []


def _chapter(number, text):
    return {"number": number, "content": text}


