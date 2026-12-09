"""质检校准样本清单契约。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.quality_calibrate import (
    CalibrationSample,
    evaluate_samples,
    load_sample_manifest,
    calibration_grade,
)


def test_manifest_requires_labels_source_and_license(tmp_path):
    path = tmp_path / "samples.json"
    path.write_text(json.dumps({"samples": [{"id": "x", "text": "文本", "label": "good"}]},
                               ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="source"):
        load_sample_manifest(path)


def test_confusion_matrix_and_per_genre_recall():
    samples = [
        CalibrationSample("g1", "good", "科幻", "authorized_corpus", "正文一", 85, True),
        CalibrationSample("g2", "good", "言情", "authorized_corpus", "正文二", 55, True),
        CalibrationSample("b1", "bad", "科幻", "authorized_corpus", "正文三", 82, True),
        CalibrationSample("b2", "bad", "言情", "authorized_corpus", "正文四", 40, True),
    ]
    result = evaluate_samples(samples, threshold=70)
    assert result["confusion_matrix"] == {"tp": 1, "tn": 1, "fp": 1, "fn": 1}
    assert result["good_mean_score"] == 70
    assert result["bad_mean_score"] == 61
    assert result["genres"]["科幻"]["bad_recall"] == 0.0
    assert result["separation"]["score_gap"] == 9
    assert result["calibration_grade"] == 2
    assert result["publication_calibrated"] is False


def test_insufficient_external_corpus_cannot_claim_grade_3():
    result = evaluate_samples([
        CalibrationSample("s1", "good", "科幻", "synthetic_smoke", "文本", 90),
    ], threshold=70)
    assert result["calibration_grade"] == 0
    assert result["publication_calibrated"] is False
    assert "授权" in result["limitations"][0]


def test_missing_score_is_excluded_not_counted_as_pass():
    samples = [CalibrationSample("b1", "bad", "科幻", "authorized_corpus", "文本", None)]
    result = evaluate_samples(samples, threshold=70)
    assert result["unscored"] == 1
    assert result["confusion_matrix"]["tn"] == 0
    assert result["metrics"]["coverage"] == 0.0


def test_grade_requires_genre_and_human_labels():
    assert calibration_grade(
        authorized_samples=30, genres=3, human_reviewed=True,
        good_count=15, bad_count=15, minimum_bad_recall=0.75,
        maximum_good_false_pass=0.15,
    ) == 3
    assert calibration_grade(
        authorized_samples=10, genres=1, human_reviewed=False,
        good_count=5, bad_count=5, minimum_bad_recall=0.9,
        maximum_good_false_pass=0.05,
    ) < 3
