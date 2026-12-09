# -*- coding: utf-8 -*-
"""AI 套路词数据保留与 prompt 去毒性约束测试。

WP0 已改变旧契约：词表继续作为离线信号和显式 enforce 数据保留，
但默认生成/重写/降级质检 prompt 不再注入完整禁词清单或要求按词频打分。
"""
import inspect

import core.chapter_generator as cg
from core.genre_awareness import AI_CLICHE_TERMS, GenreAwareness


def _generator():
    gen = cg.ChapterGenerator.__new__(cg.ChapterGenerator)
    gen._ai_controller_ref = None
    gen._log = lambda *a, **kw: None
    return gen


def _build_prompt(gen):
    return gen._build_quality_check_prompt(
        content="测试正文。他缓缓睁开双眼。",
        chapter_num=1,
        task_plan={"genre": "仙侠", "style": "自然流畅"},
        chapter_outline={"summary": "测试大纲"},
    )


def test_quality_prompt_does_not_carry_cliche_checklist_or_frequency_score():
    gen = _generator()
    prompt = _build_prompt(gen)
    cliche_words = GenreAwareness.get_instance().get_ai_cliche_terms()
    for probe in ("嘴角勾起", "瞳孔骤缩", "时光荏苒"):
        assert probe in cliche_words, f"前置: 权威清单应保留[{probe}]"
        assert probe not in prompt, f"默认质检 prompt 不得注入禁词[{probe}]"
    assert "ai_cliche_score" not in prompt
    assert "AI 写作痕迹专项审查" not in prompt
    assert "保留事实" in prompt and "重复解释" in prompt


def test_quality_prompt_source_has_no_cliche_list_wiring():
    src = inspect.getsource(cg.ChapterGenerator._build_quality_check_prompt)
    assert "_get_extended_ai_cliche_words" not in src
    assert "ai_cliche_review" not in src


def test_paragraph_rewrite_prompt_has_positive_requirements_only():
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    gen = object.__new__(ChapterGenerationPipelineMixin)
    gen._ghc_char_secret_hint = lambda text: ""
    gen._log = lambda *args, **kwargs: None
    captured = []

    def fake_call(messages, options=None):
        captured.append(messages[-1]["content"])
        return {"content": "改写后的完整段落。"}

    import core.config as config
    original = config.call_ollama_safe
    config.call_ollama_safe = fake_call
    try:
        result = gen._ghc_rewrite_one_para(
            {"suggestion": "动作后的解释重复"}, "原段落内容。", "", "林照", "",
        )
    finally:
        config.call_ollama_safe = original

    assert result == "改写后的完整段落。"
    prompt = captured[0]
    assert "绝对禁止使用" not in prompt
    assert "不禁、眼眸、嘴角勾起" not in prompt
    assert "保留事实" in prompt and "重复解释" in prompt

