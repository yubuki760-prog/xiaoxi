"""P387: safe conversion helpers must uphold their "never raises" contract.

``safe_int`` / ``safe_float`` / ``safe_list`` / ``safe_dict`` /
``parse_cn_number`` are used across 80+ call sites.  Valid conversion semantics
stay unchanged; pathological numeric strings, recursive containers and
throwing ``__str__`` implementations must fall back instead of leaking.
"""
from __future__ import annotations

from typing import Any

import pytest

from core import safe_utils

ERR_BAD_STR = "boom"


class _BadStr:
    def __str__(self) -> str:
        raise RuntimeError(ERR_BAD_STR)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, -1),
        (True, 1),
        (False, 0),
        (42, 42),
        (3.9, 3),
        (float("nan"), -1),
        (float("inf"), -1),
        ("20章", 20),
        ("50万字", 500000),
        ("10w", 100000),
        (b"12", 12),
        ([7, 8], 7),
        ([], -1),
        ({"x": 1}, -1),
        (set(), -1),
        ("9" * 10000, -1),
        ("1e309", 1),
        ("", -1),
    ],
)
def test_safe_int_valid_and_pathological(value: Any, expected: int) -> None:
    assert safe_utils.safe_int(value, default=-1) == expected


def test_safe_int_big_wan_does_not_raise_overflow() -> None:
    assert safe_utils.safe_int("9" * 400 + "万", default=-1) == -1


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, -1.0),
        (True, 1.0),
        (3, 3.0),
        (3.5, 3.5),
        (float("nan"), -1.0),
        (float("-inf"), -1.0),
        (" 2.5 ", 2.5),
        ("nan", -1.0),
        ("inf", -1.0),
        ("bad", -1.0),
        ([2.5], 2.5),
        ([], -1.0),
        ({"x": 1}, -1.0),
        ("1e309", -1.0),
    ],
)
def test_safe_float_valid_and_pathological(value: Any, expected: float) -> None:
    assert safe_utils.safe_float(value, default=-1.0) == expected


def test_safe_str_and_collections_never_raise() -> None:
    assert safe_utils.safe_str(None, "d") == "d"
    assert safe_utils.safe_str(b"abc") == "abc"
    assert safe_utils.safe_str(_BadStr(), "d") == "d"
    _assert_safe_collections()


def _assert_safe_collections() -> None:
    assert safe_utils.safe_list(None) == []
    assert safe_utils.safe_list("") == []
    assert safe_utils.safe_list("x") == ["x"]
    assert safe_utils.safe_list((1, 2)) == [1, 2]
    assert safe_utils.safe_dict(None) == {}
    assert safe_utils.safe_dict([("a", 1)]) == {}
    original = {"a": 1}
    assert safe_utils.safe_dict(original) is original


def test_parse_cn_number_pathological_strings() -> None:
    assert safe_utils.parse_cn_number(None, "d") == "d"
    assert safe_utils.parse_cn_number(True, "d") == "d"
    assert safe_utils.parse_cn_number(7, "d") == 7
    assert safe_utils.parse_cn_number(float("nan"), "d") == "d"
    _assert_valid_cn_numbers()
    _assert_invalid_cn_numbers()


def _assert_valid_cn_numbers() -> None:
    assert safe_utils.parse_cn_number("五十", "d") == 50
    assert safe_utils.parse_cn_number("5.5万", "d") == 55000


def _assert_invalid_cn_numbers() -> None:
    assert safe_utils.parse_cn_number("not-a-number", "d") == "d"
    assert safe_utils.parse_cn_number("9" * 10000, "d") == "d"
    assert safe_utils.parse_cn_number("9" * 400 + "万", "d") == "d"
    assert safe_utils.parse_cn_number(object(), "d") == "d"
