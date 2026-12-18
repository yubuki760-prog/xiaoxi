"""质检大纲输入契约：结构化设定安全渲染，角色按本章相关性选择。"""

from __future__ import annotations


def test_lore_prompt_accepts_structured_world_and_non_list_planning_fields():
    from core.quality_inspector import QualityInspector

    inspector = QualityInspector.__new__(QualityInspector)
    outline = {
        "world_setting": {"summary": "记忆可以被改写", "rules": ["不得凭空复活"]},
        "lore_secrets": {"planned": ["秘密"]},
        "hidden_truths": "真相",
        "chapters": [{
            "chapter_num": 1,
            "revelations": ["本章揭露"],
            "key_events": {"event": "非列表也不得崩溃"},
        }],
    }

    prompt = inspector._lore_prompt("正文", 1, outline)

    assert "记忆可以被改写" in prompt
    assert "不得凭空复活" in prompt
    assert "本章揭露" in prompt
    assert "非列表也不得崩溃" in prompt


def test_character_check_prioritizes_visible_and_chapter_focus_characters():
    from core.quality_inspector import QualityInspector

    captured = {}
    inspector = QualityInspector.__new__(QualityInspector)
    inspector.quality_pass_threshold = 60
    inspector._log = lambda *args, **kwargs: None

    def call_model(prompt):
        captured["prompt"] = prompt
        return {"is_consistent": True, "score": 90, "issues": [], "suggestions": []}

    inspector._call_model = call_model
    inspector._parse_ai_result = lambda result: result
    characters = [{"name": f"配角{i}", "personality": "无关"} for i in range(6)]
    characters.append({"name": "林默", "personality": "谨慎"})
    characters.append({"name": "影渊", "personality": "沉默"})
    outline = {
        "characters": characters,
        "chapters": [{"chapter_num": 1, "character_focus": ["林默"]}],
    }

    result = inspector._check_character_consistency_ai("林默检查怀表", 1, outline)

    assert result["passed"] is True
    assert "林默" in captured["prompt"]
    assert "影渊" not in captured["prompt"]
    assert "未在本章出场" in captured["prompt"] or "未出场" in captured["prompt"]
