"""P389: robust parser/converter must honor their fallback contract.

LLM output can contain huge digit runs, NaN/Infinity or arbitrary objects.
Valid JSON repair and conversion confidence/method labels stay unchanged; only
exception leakage and non-finite numeric results are corrected.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.robust_parser import (
    RobustTypeConverter,
    robust_parse_json,
    safe_float,
    safe_int,
    safe_json_loads,
    safe_list,
)


@pytest.mark.parametrize("value", [None, 7, object(), b"{}"])
def test_parse_non_text_returns_failed(value: Any) -> None:
    result = robust_parse_json(value)
    assert result.success is False
    assert result.data is None


def test_safe_json_loads_bad_text_and_default() -> None:
    assert safe_json_loads(cast(Any, None), {"d": 1}) == {"d": 1}
    assert safe_json_loads("not json at all", {"d": 1}) == {"d": 1}
    assert safe_json_loads('{"a": 1}') == {"a": 1}


def test_int_huge_string_does_not_raise() -> None:
    value = "9" * 10000
    result, confidence, method = RobustTypeConverter.to_int(value, default=-1)
    assert result == -1
    assert method in {"unparseable", "failed"}
    assert confidence == 0.0


def test_int_non_finite_float_returns_default() -> None:
    assert RobustTypeConverter.to_int(float("nan"), -2)[0] == -2
    assert RobustTypeConverter.to_int(float("inf"), -2)[0] == -2
    assert safe_int(float("inf"), -2) == -2


def test_float_non_finite_returns_default() -> None:
    assert RobustTypeConverter.to_float(float("nan"), -1.5)[0] == -1.5
    assert RobustTypeConverter.to_float(float("inf"), -1.5)[0] == -1.5
    assert safe_float("nan", -1.5) == -1.5
    assert safe_float("1e309", -1.5) == -1.5


def test_float_huge_string_returns_default_without_raise() -> None:
    result, _, method = RobustTypeConverter.to_float("9" * 10000, -1.0)
    assert result == -1.0
    assert method == "unparseable"


def test_bool_bad_inputs() -> None:
    assert RobustTypeConverter.to_bool("maybe", True)[0] is True
    assert RobustTypeConverter.to_bool(None, True)[0] is True
    assert RobustTypeConverter.to_bool(0)[0] is False
    assert RobustTypeConverter.to_bool(7)[0] is True


def test_list_bad_default_is_not_shared() -> None:
    first = safe_list("")
    second = safe_list("")
    assert first == []
    assert second == []
    assert first is not second


def test_list_json_and_separated_unchanged() -> None:
    value, _confidence, method = RobustTypeConverter.to_list('["a", "b"]')
    assert value == ["a", "b"]
    assert method == "json_array"
    value, _, method = RobustTypeConverter.to_list("a,b")
    assert value == ["a", "b"]
    assert method == "comma_separated"
