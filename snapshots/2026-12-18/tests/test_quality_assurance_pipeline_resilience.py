"""P316: malformed quality results must remain unverified, not abort the chapter pipeline."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.quality_assurance_pipeline import (
    PipelineLayerResult,
    QualityAssurancePipeline,
)


def _pipeline_with_scores(monkeypatch, consistency, reconciliation):
    pipeline = QualityAssurancePipeline()
    monkeypatch.setattr(pipeline, "_ensure_initialized", lambda: None)
    monkeypatch.setattr(pipeline, "_rac_setting_evolution", lambda *_: None)
    monkeypatch.setattr(pipeline, "_rac_outline_update", lambda *_: None)
    monkeypatch.setattr(pipeline, "_rac_relationship_update", lambda *_: None)
    monkeypatch.setattr(pipeline, "_rac_pacing_analysis", lambda *_: None)

    def _audit(layer1, result, *_args):
        if consistency is not _MISSING:
            layer1.module_results["consistency_audit"] = consistency

    def _rec(layer1, result, *_args):
        if reconciliation is not _MISSING:
            layer1.module_results["reconciliation"] = reconciliation

    monkeypatch.setattr(pipeline, "_rac_consistency_audit", _audit)
    monkeypatch.setattr(pipeline, "_rac_reconciliation", _rec)
    return pipeline


_MISSING = object()


@pytest.mark.parametrize("score", [None, "bad", float("nan"), {}, []])
def test_bad_consistency_score_is_unverified_not_crash(monkeypatch, score):
    pipeline = _pipeline_with_scores(
        monkeypatch, {"score": score}, _MISSING,
    )

    result = pipeline.run_after_chapter(1, "正文", {})

    assert result.quality_score is None
    assert result.score_basis == "unverified"
    assert result.unverified_reason


@pytest.mark.parametrize("score", [None, "bad", float("inf"), {}, []])
def test_bad_reconciliation_score_is_unverified_not_crash(monkeypatch, score):
    pipeline = _pipeline_with_scores(
        monkeypatch, _MISSING, {"score": score},
    )

    result = pipeline.run_after_chapter(1, "正文", {})

    assert result.quality_score is None
    assert result.score_basis == "unverified"


def test_valid_scores_still_average(monkeypatch):
    pipeline = _pipeline_with_scores(
        monkeypatch, {"score": 0.5}, {"score": 80},
    )

    result = pipeline.run_after_chapter(1, "正文", {})

    assert result.quality_score == pytest.approx(65.0)
    assert result.score_basis == "evaluated"


def test_non_mapping_setting_cards_are_skipped():
    pipeline = QualityAssurancePipeline()
    evo = SimpleNamespace(_settings={})
    cards = [
        None,
        "bad",
        7,
        {"name": "主角", "importance": "high", "content": "勇者"},
        {"name": "配角", "importance": 5},
    ]

    pipeline._init_evo_from_cards(evo, "task-1", cards)

    assert len(evo._settings["task-1"]) == 2


def test_non_iterable_setting_cards_and_outline_do_not_abort(monkeypatch):
    pipeline = QualityAssurancePipeline()
    monkeypatch.setattr(pipeline, "_ensure_initialized", lambda: None)

    result = pipeline.run_after_chapter(
        1, "正文", {"setting_cards": "bad", "outline": 7},
    )

    assert result.chapter_num == 1
    assert result.quality_score is None


def test_reconciliation_non_mapping_result_records_error():
    pipeline = QualityAssurancePipeline()
    pipeline._modules["reconciliation"] = SimpleNamespace(
        reconcile=lambda *_args, **_kwargs: None,
    )
    layer = PipelineLayerResult("设定防线")
    result = SimpleNamespace(issues_found=0)

    pipeline._rac_reconciliation(
        layer, result, [{"name": "主角"}], "正文",
    )

    assert layer.module_results == {}
    assert layer.errors
