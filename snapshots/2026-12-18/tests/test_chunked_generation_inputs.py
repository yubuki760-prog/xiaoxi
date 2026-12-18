"""分段工具的空白段、非文本段与规划异常必须显式标为不完整。"""
from __future__ import annotations

from typing import Any

from core.chunked_generation_engine import ChunkedGenerationEngine


def test_whitespace_and_non_string_segments_are_not_successful():
    engine = ChunkedGenerationEngine(log_callback=lambda *_a, **_k: None)
    segments: Any = iter(["   ", {"text": "不是正文"}, "有效正文"])

    output = engine.generate_long_text(
        4500, lambda *_args: next(segments),
    )

    assert output == "有效正文"
    assert engine.last_report["ok"] == 1
    assert engine.last_report["empty_chunks"] == [1, 2]
    assert engine.last_report["complete"] is False


def test_plan_failure_is_incomplete_not_an_empty_complete_success(monkeypatch):
    engine = ChunkedGenerationEngine(log_callback=lambda *_a, **_k: None)

    def fail_plan(_target):
        message = "bad plan"
        raise RuntimeError(message)

    monkeypatch.setattr(engine, "plan_chunks", fail_plan)
    output = engine.generate_long_text(1000, lambda *_args: "不应调用")

    assert output == ""
    assert engine.last_report["complete"] is False
    assert engine.last_report["error"] == "分段规划失败"
