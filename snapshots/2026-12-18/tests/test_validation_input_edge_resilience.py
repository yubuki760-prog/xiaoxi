"""P354：验证器自身不得被 inf、异常 __str__、非法限制或零容量追踪器击穿。"""

import enum

import pytest

from core.validation import (
    EnumValidator,
    InputQualityTracker,
    IntValidator,
    ListValidator,
    StringValidator,
    ValidationMode,
)


class _BadStr:
    def __str__(self):
        raise RuntimeError("no string for you")


class _Enum(enum.Enum):
    A = "a"


def test_int_nonfinite_and_overflow_return_validation_error():
    for value in (float("inf"), float("-inf"), float("nan"), "9" * 5000):
        result = IntValidator.validate(value, "n")
        assert not result.is_valid
        assert result.normalized_value == 0


def test_int_bad_range_bounds_return_validation_error():
    result = IntValidator.validate(3, "n", min_value="bad")
    assert not result.is_valid
    assert result.normalized_value == 3


def test_string_bad_str_conversion_does_not_escape():
    result = StringValidator.validate(_BadStr(), "name")
    assert not result.is_valid
    assert result.normalized_value == ""


def test_list_bad_length_bounds_do_not_crash():
    result = ListValidator.validate(["a"], "items", min_length="bad", max_length=None)
    assert result.normalized_value == ["a"]


def test_tracker_zero_capacity_keeps_bounded_records():
    tracker = InputQualityTracker(max_records=0)
    result = StringValidator.validate("", "name", min_length=1)
    for _ in range(3):
        tracker.record_result(result)
    assert tracker._records == []
    assert tracker.get_stats()["total_issues"] == 3


def test_enum_bad_default_is_not_accepted_as_valid(monkeypatch):
    result = EnumValidator.validate("unknown", "mode", _Enum, default_on_unknown=object())
    assert result.normalized_value is None
    assert result.is_valid is False

    none_result = EnumValidator.validate(None, "mode", _Enum, default_on_unknown=object())
    assert none_result.normalized_value is None
    assert none_result.is_valid is False


def test_validation_mode_enum_rejects_unknown_value():
    with pytest.raises(ValueError):
        ValidationMode("bad-mode")
