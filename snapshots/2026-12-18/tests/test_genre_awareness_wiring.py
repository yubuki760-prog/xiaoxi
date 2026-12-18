# -*- coding: utf-8 -*-
"""TDD 测试：chapter_generator 套路词检测接通 GenreAwareness 真实契约。

修复目标（契约方法名错配死守卫家族）：
- 臆造类名 GenreAwarenessEngine（真实类名 GenreAwareness）→ ImportError
  被豁免②吞掉 → 恒返回本地 27 词小列表，权威数据源回路饿死。
- 臆造 controller 属性名 'genre_awareness'（全库无注入源）。
真实契约（core/genre_awareness.py）：
- class GenreAwareness（L1911），GenreAwareness.get_instance() 单例（L1948）
- get_ai_cliche_terms() -> List[str] 返回 list(AI_CLICHE_TERMS)（L2206/L2215）
"""
import inspect

import core.chapter_generator as cg
from core.genre_awareness import AI_CLICHE_TERMS, GenreAwareness


def _generator():
    gen = cg.ChapterGenerator.__new__(cg.ChapterGenerator)
    gen._ai_controller_ref = None
    gen._log = lambda *a, **kw: None
    return gen


def test_cliche_words_consume_real_genre_awareness_contract():
    """套路词必须来自 GenreAwareness.get_ai_cliche_terms 权威数据源。"""
    gen = _generator()
    words = gen._get_extended_ai_cliche_words()
    assert words == list(AI_CLICHE_TERMS), (
        "套路词列表必须是 GenreAwareness 权威数据源 AI_CLICHE_TERMS"
        "（错名 GenreAwarenessEngine 导致 ImportError 饿死回路）"
    )


def test_genre_awareness_real_contract_shape():
    """真实契约护栏：类名 / 单例 / 方法必须真实存在且返回权威列表。"""
    engine = GenreAwareness.get_instance()
    assert callable(getattr(engine, "get_ai_cliche_terms", None)), \
        "GenreAwareness 必须有 get_ai_cliche_terms 契约方法"
    assert engine.get_ai_cliche_terms() == list(AI_CLICHE_TERMS)


def test_generator_source_has_no_invented_genre_class_names():
    """源码护栏：禁臆造类名与臆造 controller 属性名。"""
    src = inspect.getsource(cg)
    assert "GenreAwarenessEngine" not in src, \
        "禁臆造类名 GenreAwarenessEngine（真实类名 GenreAwareness）"
    assert "'genre_awareness'" not in src, \
        "禁臆造 controller 属性名 'genre_awareness'（全库无注入源）"
