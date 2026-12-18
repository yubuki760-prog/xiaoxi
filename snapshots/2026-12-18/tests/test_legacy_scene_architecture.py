"""P37：场景架构提示词输入归一与结构边界。"""
from __future__ import annotations

import pytest

from core.scene_architecture_engine import SceneArchitectureEngine, SceneType


@pytest.fixture
def engine():
    return SceneArchitectureEngine()


def test_enum_and_value_string_use_same_template(engine):
    from_enum = engine.generate_scene_prompt(SceneType.ACTION, "雨夜追逐")
    from_string = engine.generate_scene_prompt(" ACTION ", "雨夜追逐")

    assert from_string == from_enum
    assert "场景架构：动作场景" in from_enum
    assert "雨夜追逐" in from_enum


def test_unknown_scene_type_fails_explicitly(engine):
    with pytest.raises(ValueError, match="未知场景类型"):
        engine.generate_scene_prompt("fight_scene")


def test_characters_are_normalized_and_duplicates_removed(engine):
    prompt = engine.generate_scene_prompt(
        SceneType.DIALOGUE,
        characters=[" 张三 ", "张三", "李四", "", None],
    )

    assert "在场角色：张三, 李四" in prompt


def test_non_string_scene_description_fails_explicitly(engine):
    with pytest.raises(ValueError, match="场景描述"):
        engine.generate_scene_prompt(SceneType.QUIET, scene_description={"summary": "雨夜"})


def test_all_registered_templates_render_valid_beats(engine):
    for scene_type in SceneType:
        prompt = engine.generate_scene_prompt(scene_type, characters=["甲"])
        assert "场景节拍设计" in prompt
        assert "[张力" in prompt
