"""设定提取迭代次数不能被环境配置归零或设为负数。"""
from __future__ import annotations

import pytest

from core.ai_controller_spec_helpers import _iter_resolve_max_iterations


@pytest.mark.parametrize("value", ["0", "-5", "-1"])
def test_non_positive_iteration_environment_falls_back_to_minimum_one(monkeypatch, value):
    monkeypatch.setenv("XIAOXI_MAX_EXTRACTION_ITERATIONS", value)
    monkeypatch.delenv("XIAOXI_EXHAUSTIVE_EXTRACTION", raising=False)

    assert _iter_resolve_max_iterations(False) == 1
    assert _iter_resolve_max_iterations(True) == 1


def test_positive_value_and_exhaustive_mode_keep_existing_semantics(monkeypatch):
    monkeypatch.setenv("XIAOXI_MAX_EXTRACTION_ITERATIONS", "3")
    monkeypatch.delenv("XIAOXI_EXHAUSTIVE_EXTRACTION", raising=False)
    assert _iter_resolve_max_iterations(False) == 3

    monkeypatch.setenv("XIAOXI_EXHAUSTIVE_EXTRACTION", "1")
    assert _iter_resolve_max_iterations(False) == 24


def test_invalid_environment_uses_profile_default(monkeypatch):
    monkeypatch.setenv("XIAOXI_MAX_EXTRACTION_ITERATIONS", "many")
    monkeypatch.delenv("XIAOXI_EXHAUSTIVE_EXTRACTION", raising=False)
    assert _iter_resolve_max_iterations(False) >= 2
