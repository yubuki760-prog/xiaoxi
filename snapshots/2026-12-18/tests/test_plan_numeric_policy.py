"""FR-3/AC-3 纯数值策略契约：来源矩阵、精确舍入、修订与不可变输出。"""

from __future__ import annotations

import dataclasses
import json

import pytest

from core.plan_numeric_policy import (
    DEFAULT_CHAPTERS_WITHOUT_OUTLINE,
    FIELD_TOTAL_CHAPTERS,
    FIELD_TOTAL_WORDS,
    FIELD_WORDS_PER_CHAPTER,
    NormalizedNumericValue,
    numeric_inputs_from_dict,
    resolve_numeric_fields,
    result_to_dict,
)

T = FIELD_TOTAL_WORDS
W = FIELD_WORDS_PER_CHAPTER
C = FIELD_TOTAL_CHAPTERS
FIELDS = (T, W, C)


def _sources(explicit=(), *, others="inferred", legacy=False):
    explicit = set(explicit)
    records = {}
    for field in FIELDS:
        if field in explicit:
            records[field] = {
                "source": "user_explicit",
                "evidence": f"原文证据:{field}",
                "locked": True,
            }
        elif legacy:
            records[field] = {"source": "unknown_legacy", "evidence": ""}
        else:
            records[field] = {"source": others, "evidence": "另一通道推断"}
    return records


def _resolve(values, explicit=(), *, revise=False, sources=None, **options):
    return resolve_numeric_fields(
        values,
        number_sources=_sources(explicit) if sources is None else sources,
        revise=revise,
        **options,
    )


def _tuple(result):
    return (
        result.total_word_count.value,
        result.words_per_chapter.value,
        result.total_chapters.value,
    )


@pytest.mark.parametrize(
    ("total", "width", "chapters", "explicit", "expected"),
    [
        (100000, 2500, None, (T, W), (100000, 2500, 40)),
        (500000, 2500, None, (T, W), (500000, 2500, 200)),
        (300000, None, 30, (T, C), (300000, 10000, 30)),
        (100000, None, 30, (T, C), (100000, 3333, 30)),
        (100001, 2500, None, (T, W), (100001, 2500, 40)),
        (100000, 3000, None, (T, W), (100000, 3000, 33)),
    ],
)
def test_spec_exact_examples_create_and_revise(total, width, chapters, explicit, expected):
    values = {T: total, C: chapters}
    if width is not None:
        values[W] = width
    for revise in (False, True):
        result = _resolve(values, explicit, revise=revise)
        assert _tuple(result) == expected
        assert result.total_word_count.source == "user_explicit"
        assert result.total_chapters.value == expected[2]


@pytest.mark.parametrize(
    ("explicit", "expected", "expected_sources"),
    [
        ((), (100000, 2500, 40), {T: "derived", W: "default", C: "derived"}),
        ((T,), (100000, 2500, 40), {T: "user_explicit", W: "default", C: "derived"}),
        ((W,), (100000, 2500, 40), {T: "derived", W: "user_explicit", C: "derived"}),
        ((C,), (75000, 2500, 30), {T: "derived", W: "default", C: "user_explicit"}),
        ((T, W), (100000, 2500, 40), {T: "user_explicit", W: "user_explicit", C: "derived"}),
        ((T, C), (100000, 3333, 30), {T: "user_explicit", W: "derived", C: "user_explicit"}),
        ((W, C), (75000, 2500, 30), {T: "derived", W: "user_explicit", C: "user_explicit"}),
        (
            (T, W, C),
            (100000, 2500, 30),
            {T: "user_explicit", W: "user_explicit", C: "user_explicit"},
        ),
    ],
)
def test_explicit_source_matrix(explicit, expected, expected_sources):
    values = {T: 100000, W: 2500, C: 30}
    result = _resolve(values, explicit)
    assert _tuple(result) == expected
    for field, source in expected_sources.items():
        assert result.sources[field].source == source
    assert set(result.sources) == set(FIELDS)
    assert all(isinstance(item, NormalizedNumericValue) for item in result.sources.values())


def test_outline_chapters_used_only_when_no_explicit_chapters():
    values = {W: 2000}
    result = _resolve(values, (W,), outline_chapters=12)
    assert _tuple(result) == (24000, 2000, 12)

    without_outline = _resolve(values, (W,))
    assert without_outline.total_chapters.value == DEFAULT_CHAPTERS_WITHOUT_OUTLINE == 40


@pytest.mark.parametrize(
    ("total", "width", "raw_chapters", "clamped"),
    [(1, 2500, 0, 1), (20000000, 2500, 8000, 5000)],
)
def test_derived_chapters_clamped_with_adjudication(total, width, raw_chapters, clamped):
    result = _resolve({T: total, W: width}, (T, W))
    assert result.total_chapters.value == clamped
    assert result.total_chapters.source == "derived"
    assert any("钳制" in item for item in result.adjudications)
    assert any(str(raw_chapters) in item for item in result.adjudications)


@pytest.mark.parametrize(("total", "expected"), [(2500, 1), (12500000, 5000)])
def test_derived_chapter_valid_boundaries_are_not_adjudicated(total, expected):
    result = _resolve({T: total, W: 2500}, (T, W))
    assert result.total_chapters.value == expected
    assert not any("钳制" in item for item in result.adjudications)


def test_half_up_not_bankers_rounding():
    chapters = _resolve({T: 101250, W: 2500}, (T, W))
    assert chapters.total_chapters.value == 41
    width = _resolve({T: 10125, C: 30}, (T, C))
    assert width.words_per_chapter.value == 338


def test_explicit_positive_chapters_are_not_clamped():
    result = _resolve({T: 100000, W: 2500, C: 6000}, (T, W, C))
    assert result.total_chapters.value == 6000
    assert result.total_chapters.source == "user_explicit"
    assert not any("钳制" in item for item in result.adjudications)


def test_derived_width_has_minimum_one():
    result = _resolve({T: 1, C: 30}, (T, C))
    assert result.words_per_chapter.value == 1
    assert result.words_per_chapter.source == "derived"


def test_non_integral_half_up_records_residual():
    low = _resolve({T: 100001, W: 2500}, (T, W))
    assert low.total_chapters.value == 40
    assert any("1" in item and "舍入" in item for item in low.adjudications)

    high = _resolve({T: 100000, W: 3000}, (T, W))
    assert high.total_chapters.value == 33
    assert any("1000" in item and "舍入" in item for item in high.adjudications)
    assert high.total_chapters.formula == "ROUND_HALF_UP(total_word_count / words_per_chapter)"

    width = _resolve({T: 100000, C: 30}, (T, C))
    assert width.words_per_chapter.value == 3333
    assert any("10" in item and "舍入" in item for item in width.adjudications)


def test_explicit_three_values_conflict_is_adjudicated_without_overwrite():
    result = _resolve({T: 100000, W: 2500, C: 30}, (T, W, C))
    assert _tuple(result) == (100000, 2500, 30)
    assert len(result.adjudications) == 1
    assert "按哪个为准" in result.adjudications[0]
    assert "75000" in result.adjudications[0]


def test_inferred_and_fallback_from_two_channels_are_not_explicit():
    values = {T: 500000, W: 3000, C: 30}
    sources = {
        T: {"source": "inferred", "evidence": "语义通道A"},
        W: {"source": "fallback", "evidence": "通道B"},
        C: {"source": "user_explicit", "evidence": "原文：30章", "locked": True},
    }
    result = _resolve(values, sources=sources)
    assert _tuple(result) == (75000, 2500, 30)
    assert result.total_word_count.source == "derived"
    assert result.words_per_chapter.source == "default"
    assert result.total_chapters.source == "user_explicit"
    assert not any("按哪个为准" in item for item in result.adjudications)


def test_derived_chapters_are_unlocked_and_recomputed_on_second_revision():
    first = _resolve({T: 100000, W: 2500}, (T, W))
    assert first.total_chapters.value == 40
    assert first.total_chapters.locked is False

    revised_input = result_to_dict(first)
    revised_input[T] = 500000
    revised = resolve_numeric_fields(revised_input, revise=True)
    assert revised.total_chapters.value == 200
    assert revised.total_chapters.source == "derived"
    assert revised.total_chapters.locked is False
    assert revised.total_word_count.value == 500000


def test_unknown_legacy_preserved_without_revision_and_only_width_provisional_on_revise():
    values = {T: 100000, W: 2000, C: 30}
    sources = _sources(legacy=True)

    unchanged = resolve_numeric_fields(values, number_sources=sources)
    assert _tuple(unchanged) == (100000, 2000, 30)
    assert unchanged.total_word_count.source == "unknown_legacy"
    assert unchanged.words_per_chapter.source == "unknown_legacy"
    assert unchanged.total_chapters.source == "unknown_legacy"
    assert not any(value.locked for value in unchanged.sources.values())

    revised_values = dict(values, total_word_count=500000)
    revised_sources = dict(sources)
    revised_sources[T] = _sources((T,))[T]
    revised = resolve_numeric_fields(
        revised_values, number_sources=revised_sources, revise=True,
    )
    assert _tuple(revised) == (500000, 2000, 250)
    assert revised.total_chapters.source == "derived"
    assert revised.words_per_chapter.source == "provisional"
    assert revised.words_per_chapter.locked is False


def test_input_constructor_reads_mapping_and_number_sources_without_mutating():
    data = {
        T: "100000",
        C: 30,
        "_number_sources": {C: {"source": "user_explicit", "evidence": "三十章"}},
    }
    original = dict(data)
    inputs = numeric_inputs_from_dict(data)
    assert inputs[T].source == "unknown_legacy"
    assert inputs[C].source == "user_explicit"
    assert inputs[C].evidence == "三十章"
    assert inputs[C].locked is True
    assert data == original


def test_direct_keyword_call_treats_numbers_as_explicit():
    result = resolve_numeric_fields(total_word_count=300000, total_chapters=30)
    assert _tuple(result) == (300000, 10000, 30)
    assert result.words_per_chapter.source == "derived"


def test_huge_explicit_total_is_not_round_tripped_through_float():
    total = 10**30
    result = resolve_numeric_fields(total_word_count=total, words_per_chapter=1)
    assert result.total_word_count.value == total
    assert result.total_word_count.source == "user_explicit"
    assert result.total_chapters.value == 5000


def test_half_up_is_exact_for_large_integers():
    total = 10**30 + 1
    result = resolve_numeric_fields(
        {T: total, C: 2}, sources=_sources((T, C)),
    )
    assert result.words_per_chapter.value == 5 * 10**29 + 1


def test_result_and_values_are_immutable_and_json_serializable():
    result = _resolve({T: 100000, W: 2500}, (T, W))
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.total_word_count.value = 1  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.adjudications = ()  # type: ignore[misc]
    with pytest.raises(TypeError):
        result.sources[T] = result.total_word_count  # type: ignore[index]

    payload = result_to_dict(result)
    assert json.loads(json.dumps(payload, ensure_ascii=False))[T] == 100000
    assert payload["_number_sources"][C]["derived_from"] == [T, W]
    assert payload["_derived_fields"] == [C]
    assert payload["_explicit_fields"] == [T, W]
