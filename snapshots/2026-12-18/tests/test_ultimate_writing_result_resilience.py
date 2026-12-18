"""P327: malformed generation results must become explicit failures, not AttributeError."""

from __future__ import annotations

from types import SimpleNamespace

from core.ultimate_writing_enhancer import UltimateWritingEnhancer


def _enhancer():
    generator = SimpleNamespace(outline_manager=None)
    enhancer = UltimateWritingEnhancer(
        generator, enable_v31=False, enable_v32=False, enable_v33=False,
    )
    return enhancer


def test_non_mapping_generation_result_returns_failure(monkeypatch):
    enhancer = _enhancer()
    monkeypatch.setattr(enhancer, "_gch_generate", lambda *_args: None)

    result = enhancer.generate_chapter("task", 1, {})

    assert result["success"] is False
    assert result["status"] == "invalid_generation_result"


def test_non_mapping_task_plan_does_not_abort_generation(monkeypatch):
    enhancer = _enhancer()
    monkeypatch.setattr(enhancer, "_gch_generate", lambda *_args: {"success": False, "error": "stop"})

    result = enhancer.generate_chapter("task", 1, None)

    assert result == {"success": False, "error": "stop"}


def test_quality_details_none_does_not_abort_record():
    enhancer = _enhancer()
    calls = []
    enhancer._orchestrator = SimpleNamespace(
        record_generation_result=lambda **kwargs: calls.append(("orchestrator", kwargs)),
    )
    enhancer._core_enhancer = SimpleNamespace(
        record_generation_result=lambda **kwargs: calls.append(("core", kwargs)),
    )
    result = {"quality_score": 80, "quality_details": None}

    enhancer._gch_record_orchestrator(result, {}, {}, "task", 1, 0)
    enhancer._gch_record_core(result, 1)

    assert [name for name, _kwargs in calls] == ["orchestrator", "core"]
    assert calls[0][1]["dimension_scores"] == {}
    assert calls[0][1]["quality_score"] == 80
    assert calls[1][1]["issues"] == []
    assert calls[1][1]["quality_score"] == 80


def test_radar_bad_score_keeps_generation_success():
    enhancer = _enhancer()
    enhancer._predictive_quality = SimpleNamespace(
        evaluate=lambda **_kwargs: {"overall_score": "bad", "passed": True},
    )
    result = {"success": True, "content": "正文"}

    enhancer._gch_radar_score(result, "正文", 1, {}, {})

    assert result["success"] is True
    assert "quality_score" not in result
