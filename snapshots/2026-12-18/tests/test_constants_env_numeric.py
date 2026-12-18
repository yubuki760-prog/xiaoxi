"""环境变量数值解析：非法文本与非有限浮点数回退显式默认值。"""
import pytest

from core.constants import _env_float, _env_int


def test_env_int_invalid_text_uses_default(monkeypatch):
    monkeypatch.setenv("P88_TEST_INT", "not-an-int")
    assert _env_int("P88_TEST_INT", 7) == 7


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "not-a-float"])
def test_env_float_rejects_non_finite_and_invalid_text(monkeypatch, raw):
    monkeypatch.setenv("P88_TEST_FLOAT", raw)
    assert _env_float("P88_TEST_FLOAT", 0.7) == 0.7


def test_env_float_accepts_finite_value(monkeypatch):
    monkeypatch.setenv("P88_TEST_FLOAT", "0.35")
    assert _env_float("P88_TEST_FLOAT", 0.7) == 0.35
