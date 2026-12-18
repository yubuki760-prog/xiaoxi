"""P360: 建项规划器对坏聊天消息/需求/数值安全，不伪造海量章节占位。"""
from __future__ import annotations

from core.writing_project_planner import WritingPlanner, _detect_genre, _extract_plot_hint


def _planner() -> WritingPlanner:
    return WritingPlanner()


def test_detect_signal_ignores_bad_message_rows_and_content():
    planner = _planner()
    result = planner.detect_writing_signal([
        None, 7, "bad", {},
        {"role": "user", "content": None},
        {"role": "user", "content": 123},
        {"role": "assistant", "content": "帮我写一部都市小说"},
    ])
    assert result["strength"] == "NONE"
    assert result["explicit_matches"] == []

    result = planner.detect_writing_signal([
        {"role": "user", "content": "帮我写一部都市小说，主角叫林默"},
    ])
    assert result["strength"] in {"EXPLICIT", "IMPLICIT", "NONE"}
    assert isinstance(result["composite_score"], float)


def test_classify_requirements_bad_rows_returns_valid_items():
    planner = _planner()
    messages = [None, {"role": "user", "content": None},
                {"role": "user", "content": "写一部50万字的都市小说，主角叫林默，共5卷100章"}]
    requirements = planner.classify_requirements(messages, {})
    values = {item["type"]: item["value"] for item in requirements}
    assert values["WORD_COUNT"] == 500000
    assert values["PROTAGONIST"] == "林默"
    assert values["VOLUMES"] == 5
    assert values["CHAPTERS"] == 100


def test_generate_plan_skips_bad_requirement_rows():
    planner = _planner()
    plan = planner.generate_project_plan([
        None, 7, "bad", {}, {"type": "GENRE"}, {"value": "都市"},
        {"type": "GENRE", "value": "悬疑", "confidence": 0.8},
        {"type": "WORD_COUNT", "value": 600000, "confidence": 0.9},
    ])
    assert plan["status"] == "DRAFT"
    assert plan["genre"] == "悬疑"
    assert plan["word_count"] == 600000
    assert plan["requirements_count"] == 2


def test_generate_plan_bad_numeric_structures_use_safe_defaults():
    planner = _planner()
    for volumes, chapters in ((0, 10), (-2, 10), ("5", 10), (5, "100"), (5, 0), (5, -1)):
        plan = planner.generate_project_plan([
            {"type": "VOLUMES", "value": volumes},
            {"type": "CHAPTERS", "value": chapters},
        ])
        assert plan["volumes"] >= 1
        assert plan["total_chapters"] >= 1
        assert isinstance(plan["sections"], list)
        assert len(plan["sections"]) <= 5000


def test_chapter_count_below_volume_count_is_structurally_consistent():
    planner = _planner()
    plan = planner.generate_project_plan([
        {"type": "VOLUMES", "value": 5},
        {"type": "CHAPTERS", "value": 1},
    ])
    assert plan["total_chapters"] == 5
    assert len(plan["sections"]) == 5
    assert plan["chapter_count_adjusted"] is True


def test_generate_plan_extreme_numbers_do_not_allocate_huge_preview():
    planner = _planner()
    plan = planner.generate_project_plan([
        {"type": "VOLUMES", "value": 10**9},
        {"type": "CHAPTERS", "value": 10**9},
    ])
    assert plan["volumes"] == 10**9
    assert plan["total_chapters"] == 10**9
    assert len(plan["sections"]) <= 5000
    assert plan["sections_truncated"] is True


def test_engineering_spec_and_prompt_bad_plan_do_not_crash():
    planner = _planner()
    plan = {
        "status": "DRAFT", "genre": None, "word_count": "bad",
        "volumes": 0, "total_chapters": "bad", "confidence": None,
        "protagonist": None, "plot_description": None,
    }
    spec = planner.generate_engineering_spec(plan)
    assert spec is not None
    assert spec["volumes"] >= 1
    assert spec["chapters_per_volume"] >= 1
    prompt = planner.build_creation_prompt(plan)
    assert "万字" in prompt or "字" in prompt
    assert "None" not in prompt


def test_empty_plan_and_non_mapping_plan():
    planner = _planner()
    assert planner.generate_engineering_spec(None) is None
    assert planner.generate_engineering_spec([]) is None
    assert planner.build_creation_prompt(None) == ""
    assert planner.build_creation_prompt([]) == ""


def test_text_detectors_non_string_and_regex_catastrophic_shapes():
    assert _detect_genre(None) == "都市"
    assert _extract_plot_hint(None) == ""
    from core.writing_project_planner import _detect_word_count

    assert _detect_word_count("9" * 5000 + "字") is None
