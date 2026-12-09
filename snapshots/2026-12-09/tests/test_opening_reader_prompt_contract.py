"""首章读者认知必须进入实际正文提示；后续章节不重复注入。"""
from core.chapter_generator import ChapterGenerator


def _generator():
    generator = ChapterGenerator()
    for name in (
        "_bcp_opening_iron_rules", "_bcp_writing_context_contract",
        "_bcp_character_state", "_bcp_project_guidance", "_bcp_narrative_contract",
        "_verify_author_directive_prompt",
    ):
        setattr(generator, name, lambda *args: None)
    generator._format_context_summary = lambda *args, **kwargs: "无前情"
    return generator


def test_first_chapter_prompt_keeps_reader_cognition_and_confirmed_identity():
    generator = _generator()
    plan = {
        "genre": "近未来都市悬疑", "project_dir": "",
        "main_character": "沈砚秋", "main_character_pronoun": "她",
        "narrative_pov": "第三人称限知",
        "world_type": "近未来都市，旧物修复与异常感知并存",
    }
    prompt = generator._build_chapter_prompt(1, plan, {}, None, {"summary": "修复怀表时发现异常"})
    assert "开篇读者认知底线" in prompt
    assert "沈砚秋" in prompt and "她" in prompt
    assert "第三人称限知" in prompt
    assert "旧物修复" in prompt
    assert "主角是谁" in prompt and "当前处境" in prompt
    assert "时代/地点" in prompt and "当前目标" in prompt


def test_first_chapter_contract_bans_meta_narration_and_waiting_padding():
    generator = _generator()
    prompt = generator._build_chapter_prompt(
        1, {"genre": "都市", "project_dir": ""}, {}, None, {"summary": "发现异常"},
    )
    assert "故事才刚刚开始" in prompt
    assert "原地等待" in prompt
    assert "新问题" in prompt or "行动方向" in prompt


def test_later_chapter_does_not_inject_first_chapter_cognition_checklist():
    generator = _generator()
    prompt = generator._build_chapter_prompt(2, {"genre": "都市", "project_dir": ""}, {}, None, {"summary": "继续调查"})
    assert "开篇读者认知底线" not in prompt
