"""设定列表保留合法复杂条目，只剔除空值并安全归一数值。"""
from __future__ import annotations

from core.spec_schema import normalize_spec, spec_has_required_core


def test_list_fields_drop_none_and_empty_containers_but_keep_valid_records():
    record = {"content": "主角必须守约", "source": "user_explicit"}
    spec = {
        "core_details": ["有效设定", None, "", [], {}, record],
        "factions": ("阵营甲", None, "阵营乙"),
        "volume_plan": [{"volume": 1, "outline": "起"}],
    }

    normalized, _ = normalize_spec(spec)

    assert normalized["core_details"] == ["有效设定", record]
    assert normalized["factions"] == ["阵营甲", "阵营乙"]
    assert normalized["volume_plan"] == [{"volume": 1, "outline": "起"}]


def test_bad_numeric_text_and_huge_values_do_not_break_required_core():
    spec = {
        "title": "作品", "genre": "悬疑", "main_character": "林远",
        "total_word_count": "bad", "words_per_chapter": None,
    }

    normalized, _ = normalize_spec(spec)

    assert normalized["total_word_count"] == 0
    assert normalized["words_per_chapter"] == 0
    assert spec_has_required_core(normalized) is False


def test_normalization_is_idempotent_for_complex_records():
    spec = {"core_details": [record := {"content": "保留映射"}], "factions": ["甲"]}

    first, _ = normalize_spec(spec)
    second, diagnostics = normalize_spec(first)

    assert second == first
    assert diagnostics == []
    assert second["core_details"] == [record]
