# -*- coding: utf-8 -*-
"""AI 套路词清单接入质检 prompt 测试（红→绿）。

接入缺失问题（#2）：
chapter_generator._get_extended_ai_cliche_words（docstring 明言
"用于质量检查中检测 AI 写作痕迹"）修复 #8 后直连 GenreAwareness 权威
AI_CLICHE_TERMS，但生产链路零调用。质检 prompt 尾注只举两例
「发现AI常用词（仿佛、似乎等）扣分」，LLM 质检检测面极窄。

断言目标（chapter_generator._build_quality_check_prompt）：
1. prompt 必须携带完整 AI 套路词清单（权威 AI_CLICHE_TERMS 代表词），
   而非"仿佛、似乎等"两例敷衍；
2. 源码护栏：质检 prompt 构建必须调用 _get_extended_ai_cliche_words()。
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


def test_quality_prompt_carries_full_cliche_checklist():
    gen = _generator()
    prompt = _build_prompt(gen)
    cliche_words = GenreAwareness.get_instance().get_ai_cliche_terms()
    # 权威清单里非"仿佛/似乎"的代表词必须进入质检清单
    for probe in ("嘴角勾起", "瞳孔骤缩", "时光荏苒"):
        assert probe in cliche_words, f"前置: 权威清单应含[{probe}]"
        assert probe in prompt, (
            f"质检 prompt 必须携带完整 AI 套路词清单（含[{probe}]），"
            f"当前 AI 常用词检测段缺失完整清单"
        )
    # 检测语义是"高频滥用扣分"（套路词单次出现正常），不能是出现即扣
    assert "高频" in prompt or "滥用" in prompt, (
        "AI 套路词检测指令必须是高频/滥用语义（避免误杀正常文学描写）"
    )


def test_quality_prompt_builder_calls_extended_cliche_words():
    src = inspect.getsource(cg.ChapterGenerator._build_quality_check_prompt)
    assert "_get_extended_ai_cliche_words" in src, (
        "质检 prompt 构建必须消费 _get_extended_ai_cliche_words()（#2 接入缺失）"
    )
