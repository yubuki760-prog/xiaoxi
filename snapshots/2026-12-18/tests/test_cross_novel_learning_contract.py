"""跨作品学习的风格融合与偏好输入契约。"""
from __future__ import annotations

from core.cross_novel_learning_system import CrossNovelLearningSystem
from core.style_transfer_engine import StyleFingerprint


def _system(tmp_path):
    system = CrossNovelLearningSystem.__new__(CrossNovelLearningSystem)
    system._initialized = False
    system.__init__(persistence_dir=tmp_path)
    return system


def test_unequal_feature_vectors_are_not_averaged_as_prefix(tmp_path):
    system = _system(tmp_path)
    first = StyleFingerprint(fingerprint_id="a", feature_vector=[1.0, 2.0])
    second = StyleFingerprint(fingerprint_id="b", feature_vector=[0.5])
    system._style_fingerprints = {"a": first, "b": second}

    learned = system.learn_style("target", ["a", "b"])

    assert learned.feature_vector == []


def test_preference_list_fields_reject_non_list_input(tmp_path):
    system = _system(tmp_path)

    preference = system.update_user_preference("u1", {
        "preferred_styles": "not-a-list",
        "preferred_genres": ["悬疑"],
        "liked_patterns": "bad",
    })

    assert preference.preferred_styles == []
    assert preference.preferred_genres == ["悬疑"]
    assert preference.liked_patterns == []


def test_preference_dimension_weights_require_mapping(tmp_path):
    system = _system(tmp_path)

    preference = system.update_user_preference("u2", {
        "dimension_weights": [("bad", 1.0)],
    })

    assert preference.dimension_weights == {}


def test_one_corrupt_experience_does_not_discard_valid_records(tmp_path):
    path = tmp_path / "cross_novel_experiences.json"
    path.write_text(
        '{"bad": {"experience_id": "bad"}, '
        '"good": {"experience_id": "good", "source_novel": "n1"}}',
        encoding="utf-8",
    )

    system = _system(tmp_path)

    assert "good" in system._experiences
    assert "bad" not in system._experiences
