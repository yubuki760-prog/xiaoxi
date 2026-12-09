# -*- coding: utf-8 -*-
"""开篇兜底显式标注测试(工作规则第6条:兜底必须显式标注;正常输入触发兜底即失败)

🌟 打地鼠标注:本文件锁定 _build_retention_guidance_for_arc 的兜底标注契约。
把【兜底·通用留存原则】文案改回无标注版(打地鼠式绕开源头追踪)则
test_non_opening_arc_generic_guidance_is_marked 必红;
正常开篇章若被塞进兜底文本则 test_opening_chapter_never_hits_generic_fallback 必红;
故障兜底路径丢标注则 test_engine_exception_fallback_is_marked 必红。
"""
import pytest

from core.plot_arc_generator import PlotArcGenerator


def _arc_gen():
    return object.__new__(PlotArcGenerator)


def test_opening_chapter_never_hits_generic_fallback():
    """🌟 正常开篇章(第1章)必须拿到引擎留存指导;出现兜底标注即失败(规则6)。"""
    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 1, "volume_num": 1, "total_chapters": 100, "genre_tags": ["玄幻"]}
    )
    assert text and text.strip(), "开篇章留存指导不得为空"
    assert "【兜底·通用留存" not in text, "正常输入触发兜底,测试失败(规则6)"


def test_non_opening_arc_generic_guidance_is_marked():
    """🌟 非开篇弧走通用留存原则是设计行为,但必须显式标注来源(打地鼠:去标注即红)。"""
    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 25, "volume_num": 1, "total_chapters": 100, "genre_tags": ["玄幻"]}
    )
    assert "【兜底·通用留存原则" in text, "兜底文本必须显式标注"


def test_retention_guidance_accepts_genre_fallback(monkeypatch):
    """真实计划常用 genre；留存指导不得只认旧 genre_tags。"""
    import core.opening_chapter_engine as oce

    captured = []

    def _guide(**kwargs):
        captured.append(kwargs)
        return "引擎留存指导"

    monkeypatch.setattr(oce, "get_opening_chapter_engine", lambda: type(
        "E", (), {"build_retention_guidance": staticmethod(_guide)}
    )())

    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 1, "total_chapters": 100, "genre": "都市悬疑"}
    )
    assert text == "引擎留存指导"
    assert captured[-1]["genre_tags"] == ["都市悬疑"]

    _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 1, "genre": "玄幻", "genre_tags": ["悬疑"]}
    )
    assert captured[-1]["genre_tags"] == ["悬疑"]


@pytest.mark.allow_quiet_fallback(reason="本用例主动触发引擎异常,验证兜底标注(规则6豁免)")
def test_engine_exception_fallback_is_marked(monkeypatch):
    """🌟 引擎异常的故障兜底路径同样必须显式标注(打地鼠:故障兜底丢标注即红)。"""
    import core.opening_chapter_engine as oce

    def _boom(**kwargs):
        raise RuntimeError("engine down")

    monkeypatch.setattr(oce, "get_opening_chapter_engine", lambda: type("E", (), {"build_retention_guidance": staticmethod(_boom)})())
    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 1, "volume_num": 1, "total_chapters": 100}
    )
    assert "【兜底·通用留存原则" in text
