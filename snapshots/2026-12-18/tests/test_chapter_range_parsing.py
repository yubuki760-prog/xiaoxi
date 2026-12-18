"""章节范围解析漏章回归（GI-20261216-185823-d317ca）。

覆盖六类真实漏章/误解析：全角破折号范围、「从X写到Y」、「和」连接枚举、
范围后追加章（多指令）、范围内枚举（3-5、8）、负号章节号必须判无效。
"""
import pytest

from core.chapter_range_policy import noncontiguous_chapter_selection
from core.intent_analyzer import IntentAnalyzer
from core.intent_schema import normalize_chapter_intent_params


@pytest.fixture(scope="module")
def analyzer() -> IntentAnalyzer:
    return IntentAnalyzer()


def _chapters(analyzer: IntentAnalyzer, prompt: str) -> list[int]:
    return analyzer._extract_advanced_params(prompt).get("target_chapters", [])


def test_fullwidth_dash_range_expands(analyzer):
    assert _chapters(analyzer, "写第3—5章") == [3, 4, 5]


def test_cong_write_to_range_expands(analyzer):
    assert _chapters(analyzer, "从第3章写到第5章") == [3, 4, 5]


def test_he_enumeration_keeps_all(analyzer):
    assert _chapters(analyzer, "写第3章和第5章") == [3, 5]


def test_range_then_extra_chapter_not_dropped(analyzer):
    chapters = _chapters(analyzer, "写第3章到第5章然后第8章")
    assert chapters == [3, 4, 5, 8]
    assert noncontiguous_chapter_selection({"target_chapters": chapters}) is not None


def test_range_inside_list_keeps_start(analyzer):
    assert _chapters(analyzer, "写第3-5、8章") == [3, 4, 5, 8]


def test_comma_between_explicit_chapters_keeps_all(analyzer):
    assert _chapters(analyzer, "写第3章，第5章") == [3, 5]


def test_negative_chapter_rejected_not_absorbed(analyzer):
    for prompt in ("写第-3章", "写前-5章"):
        params = normalize_chapter_intent_params(analyzer._extract_advanced_params(prompt))
        assert "param_error" in params, prompt


def test_plain_cases_not_regressed(analyzer):
    assert _chapters(analyzer, "写第3章") == [3]
    assert _chapters(analyzer, "写第3-5章") == [3, 4, 5]
    assert _chapters(analyzer, "写第3到5章") == [3, 4, 5]
    assert _chapters(analyzer, "写前3章") == [1, 2, 3]
    assert _chapters(analyzer, "写第3、5、8章") == [3, 5, 8]
    assert _chapters(analyzer, "写3个") == []
