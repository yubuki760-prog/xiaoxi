"""冷读 NaN/inf 区间只丢弃对应建议，不污染同批有效结果。"""
from __future__ import annotations

from core.prose_cold_reader import ColdReadRequest, read_prose_cold


def test_non_finite_span_only_drops_bad_finding():
    text = "他猛地抬头。"
    request = ColdReadRequest(text=text, chapter=3, genre="都市")
    raw = {"findings": [
        {"start": float("nan"), "end": 3, "observation": "坏起点"},
        {"start": 0, "end": float("inf"), "observation": "坏终点"},
        {"start": 0, "end": 2, "observation": "有效建议", "decision": "keep"},
    ]}

    result = read_prose_cold(request, model_call=lambda *args, **kwargs: raw)

    assert result["status"] == "ok"
    assert len(result["findings"]) == 1
    assert result["findings"][0]["observation"] == "有效建议"
    assert result["warnings"] == ["dropped_invalid_span"]
