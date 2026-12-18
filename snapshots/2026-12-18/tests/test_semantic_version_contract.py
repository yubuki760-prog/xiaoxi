"""语义版本解析、比较与范围契约。"""
from __future__ import annotations

import pytest

from core.semantic_version import SemanticVersion, VersionRange, normalize_version


def test_new_format_one_major_is_not_converted_as_old_v1():
    parsed = SemanticVersion.parse("1.38.01")

    assert (parsed.major, parsed.feature, parsed.auto_upgrade) == (1, 38, 1)
    assert normalize_version("1.38.1") == "1.38.01"


def test_same_subsystem_versions_compare_independently_of_hash_seed():
    stock = SemanticVersion.parse("1.38.01.04.stock.02")
    evolution = SemanticVersion.parse("1.38.01.04.evolution.01")

    assert stock == SemanticVersion.parse("1.38.01.04.stock.02")
    assert stock != evolution
    assert (stock < evolution) == (str(stock) < str(evolution))


def test_missing_subsystems_sort_before_present_but_base_is_equal():
    base = SemanticVersion.parse("1.38.01")
    with_stock = SemanticVersion.parse("1.38.01.stock.02")

    assert base < with_stock
    assert base.matches_base(with_stock)


def test_range_same_major_without_min_uses_version_major():
    allowed = VersionRange(max_version="2.0.0", same_major=True)

    assert allowed.contains("1.38.01") is False
    assert allowed.contains("2.0.0") is True


def test_invalid_subsystem_pair_is_rejected_not_silently_dropped():
    with pytest.raises(ValueError, match="子系统"):
        SemanticVersion.parse("1.38.01.stock")
