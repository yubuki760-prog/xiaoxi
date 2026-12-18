"""N2 可选场景表达覆盖：无卡保持零注入，非法值不进入 prompt。"""

from core.chapter_prompt_context_mixin import ChapterPromptContextMixin
from core.prose_prompt_audit import classify_prompt_block
from core.scene_expression_override import render_scene_expression_override


class _PromptHost(ChapterPromptContextMixin):
    def _collect_arc_state(self, *args, **kwargs):
        return {}

    def _collect_memory_state(self, *args, **kwargs):
        return {}


def test_absent_or_empty_scene_override_is_empty():
    assert render_scene_expression_override({}) == ""
    assert render_scene_expression_override({"scene_purpose": "  "}) == ""
    assert render_scene_expression_override(None) == ""


def test_all_three_optional_fields_render_without_new_defaults():
    block = render_scene_expression_override({
        "scene_purpose": "通过一封旧信揭示师徒关系，不提前揭露幕后主使",
        "narrative_distance": "贴近人物",
        "expression_intensity": "克制",
    })
    assert "场景目的：通过一封旧信" in block
    assert "叙述距离：贴近人物" in block
    assert "表达强度：克制" in block
    assert "不得改变剧情事实" in block
    assert "必须" not in block.split("场景目的")[0]


def test_spec_distance_and_intensity_vocabulary_is_accepted():
    block = render_scene_expression_override({
        "narrative_distance": "冷静旁观",
        "expression_intensity": "适中",
    })
    assert "叙述距离：冷静旁观" in block
    assert "表达强度：适中" in block


def test_invalid_enum_and_non_string_purpose_are_ignored():
    block = render_scene_expression_override({
        "scene_purpose": ["不是字符串"],
        "narrative_distance": "随意跳来跳去",
        "expression_intensity": 99,
    })
    assert block == ""


def test_unknown_extra_keys_do_not_create_style_rules():
    block = render_scene_expression_override({
        "meme_count": 10,
        "required_similes": 8,
        "scene_purpose": "确认工牌异常",
    })
    assert "梗" not in block
    assert "比喻" not in block
    assert "确认工牌异常" in block


def _render_context_contract(chapter_outline):
    parts = []
    _PromptHost()._bcp_narrative_contract(2, {}, {}, chapter_outline, parts)
    return "\n".join(parts)


def test_chapter_prompt_consumes_explicit_scene_override_and_audits_it():
    prompt = _render_context_contract({
        "scene_purpose": "通过旧信确认师徒关系",
        "narrative_distance": "贴近人物",
        "expression_intensity": "克制",
    })
    assert "【本章可选表达覆盖】" in prompt
    assert "通过旧信确认师徒关系" in prompt
    assert classify_prompt_block("【本章可选表达覆盖】\n- 场景目的：x") == (
        "scene_expression_override", 15
    )


def test_existing_scene_cards_are_not_duplicated_by_optional_override_block():
    block = render_scene_expression_override({
        "scene_cards": [
            {"scene_num": 1, "purpose": "公开质疑，试探门卫反应", "location": "东门", "emotional_tone": "紧张"},
            {"scene_num": 2, "purpose": "独自核对旧工牌"},
        ],
    })
    assert block == ""
    assert "公开质疑" not in block and "独自核对" not in block


def test_saved_machine_outline_expression_fields_survive_repository_read(tmp_path):
    import json

    from core.outline_manager import OutlineManager

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps({
        "chapters": [{
            "chapter_num": 1,
            "title": "核查",
            "summary": "核对工牌记录",
            "scene_purpose": "确认身份异常",
            "narrative_distance": "冷静旁观",
            "expression_intensity": "适中",
        }],
    }, ensure_ascii=False), encoding="utf-8")
    manager = OutlineManager.__new__(OutlineManager)
    manager._get_real_project_dir = lambda task_id: str(tmp_path)
    manager._candidate_outline_dir_from_project_id = lambda task_id, real_dir: None
    manager._log = lambda *args, **kwargs: None

    loaded = manager.get_chapter_outline("task", 1)
    assert loaded["scene_purpose"] == "确认身份异常"
    assert loaded["narrative_distance"] == "冷静旁观"
    assert loaded["expression_intensity"] == "适中"
    prompt = _render_context_contract(loaded)
    assert "确认身份异常" in prompt and "冷静旁观" in prompt and "适中" in prompt


def test_chapter_prompt_has_no_scene_block_without_explicit_fields():
    assert _render_context_contract({}) == ""
