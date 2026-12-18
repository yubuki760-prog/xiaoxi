"""G1：已有大纲结构件必须到达正文 prompt；空泛卡不得冒充规划完成。"""
from __future__ import annotations

import json

from core.story_structure_context import (
    build_story_structure_block,
    merge_enhanced_structure,
    structure_card_status,
)


def test_generic_cards_are_marked_and_not_counted_as_executable():
    generic = {
        "purpose": "展示日常状态、引入核心元素、建立角色关系",
        "characters": [], "location": "主角的日常环境",
    }
    assert structure_card_status(generic) == "generic_placeholder"
    concrete = {
        "goal": "她要在关门之前取回维修单",
        "obstacle": "对方要求先说出推荐人",
        "choice": "她用一次免费维修交换查阅机会",
        "turn": "她发现单据编号被改写",
        "consequence": "后续必须解释编号来源",
    }
    assert structure_card_status(concrete) == "executable"


def test_merge_enhanced_outline_by_chapter_without_overwriting_core_summary():
    chapter = {"chapter_num": 1, "title": "第一章", "summary": "原有章节摘要"}
    enhanced = {
        "scene_cards": {"1": [{"goal": "取回维修单", "obstacle": "保管人拒绝", "turn": "发现编号"}]},
        "causal_chain": [{"chapter": 1, "because": "维修单被涂改", "consequence": "主角开始核对来源"}],
    }
    merged = merge_enhanced_structure(chapter, enhanced, chapter_num=1)
    assert merged["summary"] == "原有章节摘要"
    assert merged["scene_cards"][0]["goal"] == "取回维修单"
    assert merged["causal_chain"][0]["because"] == "维修单被涂改"
    assert merged["structure_status"] == "executable"
    assert merged["structure_source"]["enhancement"] == "enhanced_outline.json"


def test_prompt_block_contains_only_concrete_story_direction():
    chapter = {
        "chapter_num": 2,
        "scene_cards": [
            {"scene_num": 1, "goal": "守住摊位", "obstacle": "暴雨和退货同时到来",
             "choice": "先赔偿老顾客", "turn": "退货单牵出仓库问题",
             "consequence": "供应商撤回合作", "information_delta": ["她知道货单有假"]},
            {"purpose": "展示日常、引入元素"},
        ],
        "causal_chain": [{"because": "她公开退货单", "consequence": "供应商施压"}],
        "open_consequences": [{"consequence_id": "c1", "description": "赔偿款尚未凑齐", "status": "open"}],
    }
    block = build_story_structure_block(chapter, chapter_num=2)
    assert "守住摊位" in block
    assert "暴雨和退货同时到来" in block
    assert "供应商撤回合作" in block
    assert "她知道货单有假" in block
    assert "赔偿款尚未凑齐" in block
    assert "展示日常" not in block
    assert "不强制每章" in block


def test_missing_structure_is_explicit_not_fabricated():
    block = build_story_structure_block({"summary": "过渡章"}, chapter_num=3)
    assert "结构件未提供" in block
    assert "generic_placeholder" not in block


def test_first_chapter_without_structure_card_still_requires_story_start():
    block = build_story_structure_block({"summary": "主角修复旧物"}, chapter_num=1)
    assert "结构件未提供" in block
    assert "不补造强冲突、反转或章末钩子" not in block
    assert "尽早明确主角" in block
    assert "当前目标" in block and "章末" in block
    assert "原地等待" in block


def test_machine_outline_key_scenes_and_purpose_are_executable_direction():
    chapter = {
        "chapter_num": 1,
        "summary": "修复怀表时发现异常记忆",
        "key_scenes": ["拆解时发现齿轮被非物理力量扭曲", "触碰核心部件看见十年前雨夜"],
        "scene_purpose": "通过怀表修复引入异常线索，建立主角与旧案的联系",
        "character_focus": ["沈砚秋"],
    }
    block = build_story_structure_block(chapter, chapter_num=1)
    assert "关键场景/节拍" in block
    assert "齿轮被非物理力量扭曲" in block
    assert "十年前雨夜" in block
    assert "通过怀表修复引入异常线索" in block
    assert "结构件未提供" not in block


def test_repository_outline_reaches_real_prompt_snapshot(tmp_path, monkeypatch):
    from core.chapter_generator import ChapterGenerator
    from core.outline_manager import OutlineManager

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps({
        "chapters": [{"chapter_num": 1, "title": "第一章", "summary": "原摘要"}],
    }, ensure_ascii=False), encoding="utf-8")
    (outline_dir / "enhanced_outline.json").write_text(json.dumps({
        "scene_cards": {"1": [{"goal": "把修好的灯送回柜台", "obstacle": "顾客拒绝承认送修记录",
                              "turn": "她找到机身刻号", "consequence": "双方必须核对原始工单"}]},
        "causal_chain": [],
    }, ensure_ascii=False), encoding="utf-8")

    repo = object.__new__(OutlineManager)
    repo._log = lambda *args, **kwargs: None
    repo._get_real_project_dir = lambda task_id: str(tmp_path)
    repo._candidate_outline_dir_from_project_id = lambda task_id, real: ""
    repo._outline_exists_cache = {}
    repo._outline_content_cache = {}
    outline = repo.get_chapter_outline("task", 1)
    assert outline["scene_cards"][0]["goal"] == "把修好的灯送回柜台"

    generator = ChapterGenerator.__new__(ChapterGenerator)
    generator._log = lambda *args, **kwargs: None
    generator._bcp_opening_iron_rules = lambda *args: None
    generator._bcp_opening_guidance = lambda *args: None
    generator._format_context_summary = lambda *args, **kwargs: "无前情"
    generator._bcp_writing_context_contract = lambda *args: None
    generator._bcp_character_state = lambda *args: None
    generator._bcp_world_constraints = lambda *args: None
    generator._bcp_project_guidance = lambda *args: None
    generator._bcp_narrative_contract = lambda *args: None
    generator._verify_author_directive_prompt = lambda *args: None
    prompt = generator._build_chapter_prompt(
        1, {"genre": "都市", "project_dir": str(tmp_path)}, {}, None, outline,
    )
    assert "把修好的灯送回柜台" in prompt
    assert "顾客拒绝承认送修记录" in prompt
    assert generator._last_structure_consumption["status"] == "executable"


def test_enhanced_file_loader_keeps_project_isolation_and_bad_json_visible(tmp_path):
    from core.story_structure_context import load_enhanced_outline

    other = tmp_path / "other"
    other.mkdir()
    path = tmp_path / "01_大纲" / "enhanced_outline.json"
    path.parent.mkdir(parents=True)
    path.write_text("{", encoding="utf-8")
    loaded = load_enhanced_outline(tmp_path)
    assert loaded["status"] == "unavailable"
    assert loaded["data"] == {}
    assert loaded["error"]
    assert load_enhanced_outline(other)["status"] == "not_applicable"
