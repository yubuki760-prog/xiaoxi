"""Schema numbers must be finite before reaching runtime and LLM options."""

from __future__ import annotations

import pytest

from core.schema_guard import gnum


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_float_falls_back(value):
    assert gnum({"num_ctx": value}, "num_ctx", 8192) == 8192


@pytest.mark.parametrize("value", ["nan", "NaN", "inf", "-inf", "1e10000"])
def test_non_finite_numeric_string_falls_back(value):
    assert gnum({"num_ctx": value}, "num_ctx", 2048) == 2048


def test_finite_numbers_and_falsy_zero_keep_existing_semantics():
    assert gnum({"n": 0}, "n", 9) == 0
    assert gnum({"n": "4096"}, "n", 9) == 4096
    assert gnum({"n": "0.7"}, "n", 9) == pytest.approx(0.7)
    assert gnum({"n": False}, "n", 9) == 9
    assert gnum({"n": None}, "n", None) is None


def test_huge_integer_is_not_rejected_by_float_conversion():
    huge = 10**400
    assert gnum({"n": huge}, "n", 9) is huge
