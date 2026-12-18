from __future__ import annotations

import pytest

from core.dialog_analyzer import DialogAnalyzer


@pytest.fixture
def analyzer() -> DialogAnalyzer:
    return DialogAnalyzer(log_callback=lambda *args, **kwargs: None)


def test_llm_normalization_preserves_creative_constraints(analyzer):
    spec = analyzer._validate_and_normalize({
        "title": "雨夜修件人",
        "core_details": ["主角必须主动查证"],
        "forbidden_settings": ["不要后宫"],
        "writing_style": "冷硬克制",
        "main_character_pronoun": "她",
    })

    assert spec is not None
    assert spec["core_details"] == ["主角必须主动查证"]
    assert spec["forbidden_settings"] == ["不要后宫"]
    assert spec["writing_style"] == "冷硬克制"
    assert spec["main_character_pronoun"] == "她"


def test_raw_requirements_route_rejections_and_preserve_positive_details(analyzer):
    spec = analyzer._validate_and_normalize({
        "title": "雨夜修件人",
        "core_details": ["已有设定"],
        "user_raw_requirements": "不要后宫\n已有设定\n主角必须主动查证",
    })

    assert spec is not None
    assert spec["user_raw_requirements"] == "不要后宫\n已有设定\n主角必须主动查证"
    assert spec["core_details"] == ["已有设定", "主角必须主动查证"]
    assert spec["forbidden_settings"] == ["不要后宫"]
    assert spec["user_rejections"] == ["不要后宫"]


@pytest.mark.parametrize("value", [True, False, float("nan"), float("inf"), "not-a-number", -1])
def test_invalid_numeric_values_fall_back_to_default(analyzer, value):
    spec = analyzer._validate_and_normalize({
        "title": "雨夜修件人",
        "total_word_count": value,
        "words_per_chapter": 2000,
    })

    assert spec is not None
    assert spec["total_word_count"] == 50000
    assert spec["total_chapters"] == 25


@pytest.mark.parametrize("value", [True, float("inf"), 0, -2])
def test_invalid_total_chapters_are_derived_not_poisoned(analyzer, value):
    spec = analyzer._validate_and_normalize({
        "title": "雨夜修件人",
        "total_word_count": 50000,
        "words_per_chapter": 2000,
        "total_chapters": value,
    })

    assert spec is not None
    assert spec["total_chapters"] == 25


def test_real_extract_entry_preserves_modern_term_in_forbidden_constraint(analyzer, monkeypatch):
    parsed = {
        "title": "长安断案",
        "genre": "古代",
        "core_details": ["主角以书信查明真相"],
        "forbidden_settings": ["不要手机"],
        "user_raw_requirements": "不要手机",
    }
    monkeypatch.setattr(analyzer, "_extract_with_llm", lambda text: parsed)

    spec = analyzer.extract_spec(user_prompt="写古代断案故事，不要手机")

    assert spec["forbidden_settings"] == ["不要手机"]
    assert spec["user_raw_requirements"] == "不要手机"


def test_llm_prompt_keeps_negated_modern_term_but_filters_positive_use(analyzer, monkeypatch):
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs["messages"][0]["content"])
        return {"success": False, "error": "stop after prompt capture"}

    monkeypatch.setattr("core.dialog_analyzer.call_ollama_safe", fake_call)
    analyzer.MAX_EXTRACT_RETRIES = 1
    text = "写古代故事，不要手机。主角用手机联络同伴。"

    analyzer._extract_with_llm(text)

    assert len(captured) == 1
    assert "不要手机" in captured[0]
    assert "主角用[时代错位]联络同伴" in captured[0]


def test_empty_core_details_only_uses_positive_user_messages(analyzer, monkeypatch):
    monkeypatch.setattr(analyzer, "_extract_with_llm", lambda text: {
        "title": "长安断案",
        "genre": "古代",
        "forbidden_settings": ["不要手机"],
    })
    conversation = [
        {"role": "user", "content": "写一个断案故事，不要手机。"},
        {"role": "assistant", "content": "建议主角使用手机联系同伴。"},
    ]

    spec = analyzer.extract_spec(conversation=conversation, user_prompt="主角必须主动查证。")

    details = "\n".join(spec["core_details"])
    assert "主角必须主动查证" in details
    assert "建议主角使用" not in details
    assert "联系同伴" not in details
    assert not any("不要手机" in item for item in spec["core_details"])


def test_numeric_units_and_chapters_are_normalized(analyzer):
    spec = analyzer._validate_and_normalize({
        "title": "雨夜修件人",
        "total_word_count": "50万字",
        "words_per_chapter": "2000字",
        "total_chapters": "12",
    })

    assert spec is not None
    assert spec["total_word_count"] == 500000
    assert spec["words_per_chapter"] == 2000
    assert spec["total_chapters"] == 12
