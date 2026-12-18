"""Chapter cards must use the outline of the chapter being persisted."""

from __future__ import annotations

from core.chapter_card_manager import ChapterCardManager


def _manager(tmp_path):
    return ChapterCardManager(log_callback=lambda *_a, **_k: None, project_dir=tmp_path)


def _outline():
    return {
        "chapters": [
            {"chapter_num": 1, "summary": "第一章的完整剧情摘要：主角离开家乡，踏上漫长的修行旅途。"},
            {"chapter_num": 2, "summary": "第二章的完整剧情摘要：主角进入山城，在旧驿站发现神秘线索。"},
            {"chapter_num": 3, "summary": "第三章的完整剧情摘要：主角追查线索，与幕后之人初次交锋。"},
        ],
    }


def test_second_chapter_summary_does_not_reuse_first_outline(tmp_path):
    manager = _manager(tmp_path)

    result = manager.create_chapter_card(
        chapter_num=2,
        content="正文段落。" * 30,
        outline_data=_outline(),
        quality_result={"overall_score": 90, "passed": True},
    )

    assert result["success"] is True
    assert "第二章" in result["card"]["plot_summary"]
    assert "第一章" not in result["card"]["plot_summary"]


def test_missing_outline_chapter_falls_back_to_content_not_another_chapter(tmp_path):
    manager = _manager(tmp_path)
    content = "这是本章真实正文的开头段落，包含当前场景。\n\n这是本章真实正文的结尾段落，留下悬念。"

    summary = manager._extract_plot_summary(content, _outline(), chapter_num=99)

    assert "第一章" not in summary
    assert "第二章" not in summary
    assert "当前场景" in summary


def test_accepted_summary_and_verified_facts_replace_fragment_heuristics(tmp_path):
    manager = _manager(tmp_path)
    content = "沈砚秋检查芯片。她知这事并不简单。" * 12
    summary = "沈砚秋发现芯片中的谋杀影像，决定继续追查。"
    facts = {
        "character_entries": [
            {"name": "沈砚秋", "role": "修复师", "evidence": "沈砚秋检查芯片"},
            {"name": "林默", "role": "队长", "evidence": "林默出现在影像中"},
        ],
        "timeline_events": [{"event": "沈砚秋读取芯片", "evidence": "读取芯片"}],
        "hooks": [{"name": "加密签名", "description": "签名指向安全局", "evidence": "加密签名"}],
        "entities": [{"name": "安全局", "description": "城市安全机构"}],
    }
    result = manager.create_chapter_card(
        chapter_num=1, content=content,
        accepted_summary=summary, facts=facts,
        fact_verification={"semantic_status": "checked"},
        task_plan={"setting_cards": []},
    )
    card = result["card"]
    assert card["summary"] == summary
    assert card["plot_summary"] == summary
    assert card["characters"] == ["沈砚秋", "林默"]
    assert card["key_events"] == ["沈砚秋读取芯片"]
    assert card["foreshadowing"][0]["name"] == "加密签名"
    assert card["semantic_status"] == "facts_checked"
    assert card["summary_source"] == "actual_chapter_summary"


def test_without_reliable_character_sources_fragments_are_not_certified(tmp_path):
    manager = _manager(tmp_path)
    result = manager.create_chapter_card(
        chapter_num=1, content="她知这件事不简单。明白你在担心。" * 10,
        task_plan={"setting_cards": []},
    )
    card = result["card"]
    assert "她知" not in card["characters"]
    assert card["character_status"] == "not_extracted"


def test_character_cards_with_missing_name_do_not_crash(tmp_path):
    manager = _manager(tmp_path)
    content = "主角走进山城。" * 20
    task_plan = {"setting_cards": [{"entity_type": "character", "summary": "没有名字"}]}

    result = manager.create_chapter_card(2, content, task_plan=task_plan)

    assert result["success"] is True
