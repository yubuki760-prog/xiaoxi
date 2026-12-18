"""TR4.2：未出场配角不进 OOC，计划必登场却缺席必须可见。"""
from core.character_focus_contract import (
    missing_planned_characters,
    select_relevant_characters,
)

CHARACTERS = [
    {"name": "沈砚秋", "role": "主角"},
    {"name": "陈默", "role": "配角"},
    {"name": "林七", "role": "配角"},
]
CHAPTERS = [{
    "chapter_num": 3,
    "character_focus": ["沈砚秋", "陈默"],
}]


def test_only_actual_or_explicit_focus_characters_are_selected_for_ooc():
    content = "沈砚秋推开门，林七站在雨里。"
    selected = select_relevant_characters(content, 3, CHAPTERS, CHARACTERS)
    names = [item["name"] for item in selected]
    assert "沈砚秋" in names and "林七" in names
    assert "陈默" not in names, "未出场且无实际内容的配角不应进入OOC行为审查"


def test_planned_character_missing_is_reported_not_silently_absent():
    findings = missing_planned_characters("沈砚秋独自修复录音机。", 3, CHAPTERS, CHARACTERS)
    assert len(findings) == 1
    assert findings[0]["character"] == "陈默"
    assert findings[0]["requires_review"] is True
    assert findings[0]["requires_revision"] is False


def test_gateway_surfaces_planned_absence_as_advisory_without_rejecting():
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "score": 85, "passed": True, "coverage": 1.0, "score_basis": "evaluated",
        "character_focus_context": {"chapters": CHAPTERS, "characters": CHARACTERS},
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": "沈砚秋独自修好录音机并出门。"},
        task_plan={"words_per_chapter": 0}, chapter=3,
    )
    assert decision.passed is True
    assert inspection["character_focus_advisories"][0]["character"] == "陈默"


def test_unplanned_absent_supporting_character_is_not_a_problem():
    assert missing_planned_characters("沈砚秋与陈默交谈。", 3, CHAPTERS, CHARACTERS) == []
    other_chapters = [{"chapter_num": 3, "character_focus": ["沈砚秋"]}]
    assert missing_planned_characters("沈砚秋行动。", 3, other_chapters, CHARACTERS) == []
