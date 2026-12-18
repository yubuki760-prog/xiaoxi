"""元认知持久化统计损坏时不得把 NaN、越界分或伪计数注入决策上下文。"""
from __future__ import annotations

import json

import pytest

from core import meta_cognition_engine as meta


@pytest.mark.parametrize("average", [float("nan"), float("inf"), -0.1, 1.1, "bad", True])
def test_invalid_average_quality_returns_zero_trend(tmp_path, monkeypatch, average):
    state = tmp_path / "cognition_state.json"
    state.write_text(json.dumps({
        "cumulative_decisions": 3,
        "average_quality": average,
        "quality_trend": "improving",
    }), encoding="utf-8")
    monkeypatch.setattr(meta, "COGNITION_STATE_FILE", state)

    assert meta.MetaCognitionEngine().get_decision_quality_trend() == {
        "total_decisions_evaluated": 0,
        "recent_average": 0.0,
        "trend": "stable",
    }


@pytest.mark.parametrize("total", [True, 1.5, "12", -1])
def test_invalid_decision_count_returns_zero_trend(tmp_path, monkeypatch, total):
    state = tmp_path / "cognition_state.json"
    state.write_text(json.dumps({
        "cumulative_decisions": total,
        "average_quality": 0.8,
        "quality_trend": "improving",
    }), encoding="utf-8")
    monkeypatch.setattr(meta, "COGNITION_STATE_FILE", state)

    result = meta.MetaCognitionEngine().get_decision_quality_trend()
    assert result["total_decisions_evaluated"] == 0
    assert result["trend"] == "stable"
