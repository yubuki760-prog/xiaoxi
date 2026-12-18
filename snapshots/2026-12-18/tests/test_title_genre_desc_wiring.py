# -*- coding: utf-8 -*-
"""书名生成题材描述契约接线测试（红→绿）。

真实契约（core/genre_awareness.py）：
- 类名 GenreAwareness（无 get_genre_awareness 函数、无 get_genre_info 方法）
- 题材描述由 _GENRE_PROPERTIES 属性拼装（get_property(genre, prop, default)），
  无 "description" 键。

断言目标（project_creation_quality_enhancer.generate_quality_book_title）：
1. prompt 的「题材描述」位必须含真实属性值（如仙侠=古代架空），
   不再是 get_genre_awareness()/get_genre_info() 臆造链被 pass 吞后
   恒等于 genre 名的重复值；
2. 源码护栏：禁臆造函数名/方法名字面量。
"""
import inspect

import pytest

import core.project_creation_quality_enhancer as pqe
from core.genre_awareness import GenreAwareness


def _capture_prompt(monkeypatch, genre="仙侠"):
    """patch LLM 消费点，返回书名生成函数实际发出的 prompt。"""
    captured = {}

    def fake_llm(messages, options=None):
        captured["prompt"] = messages[0]["content"] if messages else ""
        return "《问道苍穹》\n剑起青云\n仙路长歌"

    monkeypatch.setattr(pqe, "_call_llm_safe", fake_llm)
    titles = pqe.generate_quality_book_title(
        genre, user_prompt="凡人修仙逆袭", main_character="李玄"
    )
    return captured["prompt"], titles


def test_title_prompt_consumes_real_genre_properties(monkeypatch):
    prompt, titles = _capture_prompt(monkeypatch, genre="仙侠")
    ga = GenreAwareness.get_instance()
    era = str(ga.get_property("仙侠", "era", ""))
    power = str(ga.get_property("仙侠", "power_system", ""))
    assert era and power, "前置: 仙侠预定义属性应存在"
    assert era in prompt, (
        f"书名 prompt 的题材描述位必须含真实属性值[{era}]，"
        f"当前 prompt:\n{prompt!r}"
    )
    assert power in prompt, (
        f"书名 prompt 的题材描述位必须含真实属性值[{power}]，"
        f"当前 prompt:\n{prompt!r}"
    )
    # 题材描述不能只是题材名自身（原三重臆造被吞后的退化行为）
    assert "题材描述：仙侠" not in prompt.replace(" ", ""), (
        "题材描述位退化为重复题材名（臆造契约被 except pass 吞掉的表现）"
    )
    assert titles == ["问道苍穹", "剑起青云", "仙路长歌"], (
        f"书名生成主流程不受影响: {titles}"
    )


def test_no_invented_genre_function_names_in_source():
    src = inspect.getsource(pqe)
    assert "get_genre_awareness" not in src, (
        "禁止臆造函数名 get_genre_awareness（真实契约是 "
        "GenreAwareness.get_instance()）"
    )
    assert "get_genre_info" not in src, (
        "禁止臆造方法名 get_genre_info（真实契约是 get_property 等属性查询）"
    )
