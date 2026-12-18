"""进化质量评分不得把缺失证据当作成功。"""
from __future__ import annotations

from core.evolution_quality_guardian import EvolutionQualityGuardian


def _guardian(tmp_path):
    return EvolutionQualityGuardian(tmp_path)


def test_missing_detection_is_unverified_not_success(tmp_path):
    guardian = _guardian(tmp_path)

    vector = guardian._compute_capability_vector({})

    assert vector["validation_rate"] == 0.0


def test_missing_learning_is_unverified_not_success(tmp_path):
    guardian = _guardian(tmp_path)

    vector = guardian._compute_capability_vector({})

    assert vector["self_learning"] == 0.0


def test_claimed_applied_count_cannot_exceed_patch_evidence(tmp_path):
    guardian = _guardian(tmp_path)

    vector = guardian._compute_capability_vector({
        "applied_count": 20,
        "rejected_count": 0,
        "applied_patches": [{"id": "only-one", "file": "core/a.py"}],
    })

    assert vector["patch_volume"] == 1 / 20


def test_empty_report_quality_does_not_receive_validation_credit(tmp_path):
    guardian = _guardian(tmp_path)

    quality = guardian._compute_quality_score({})

    assert quality == 0.0


def test_non_finite_loaded_weight_does_not_poison_quality(tmp_path):
    guardian = _guardian(tmp_path)
    guardian._capability_weights["validation_rate"] = float("nan")

    quality = guardian._compute_quality_score({"run_detection": {"success": True}})

    assert quality == 0.0
