"""P34：情感提示词的合法输入、强度边界与章节上下文。"""
from __future__ import annotations

import math

import pytest

from core.emotional_resonance_engine import EmotionalResonanceEngine, EmotionType


@pytest.fixture
def engine():
    return EmotionalResonanceEngine()


def test_enum_and_value_string_resolve_same_anchor(engine):
    from_enum = engine.generate_emotion_prompt(EmotionType.SADNESS)
    from_string = engine.generate_emotion_prompt(" sadness ")

    assert "情感共鸣设计：sadness" in from_enum
    assert from_string == from_enum


def test_outline_emotion_context_is_included(engine):
    prompt = engine.generate_emotion_prompt(
        EmotionType.TENSION,
        context="章节情绪：倒计时结束前救出同伴",
    )

    assert "章节情感依据" in prompt
    assert "倒计时结束前救出同伴" in prompt


@pytest.mark.parametrize("intensity", [-0.01, 1.01, math.nan, math.inf, None, "high", True])
def test_invalid_intensity_fails_explicitly(engine, intensity):
    with pytest.raises(ValueError, match="强度"):
        engine.generate_emotion_prompt(EmotionType.FEAR, intensity=intensity)
    with pytest.raises(ValueError, match="强度"):
        engine.get_emotional_anchor(EmotionType.FEAR, intensity=intensity)


def test_unknown_emotion_fails_instead_of_silently_empty_prompt(engine):
    with pytest.raises(ValueError, match="未知情感类型"):
        engine.generate_emotion_prompt("unknown_emotion")


def test_supported_emotion_without_anchor_remains_empty(engine):
    assert engine.generate_emotion_prompt(EmotionType.ANGER) == ""


def test_valid_boundary_intensity_is_rendered(engine):
    assert "强度0%" in engine.generate_emotion_prompt(EmotionType.JOY, intensity=0)
    assert "强度100%" in engine.generate_emotion_prompt(EmotionType.JOY, intensity=1.0)
