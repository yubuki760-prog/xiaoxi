"""风格指纹相似度与一致性反馈契约。"""
from __future__ import annotations

from core.style_transfer_engine import StyleFingerprint, StyleTransferEngine


def test_feature_vectors_with_different_dimensions_are_not_compared_as_prefix():
    shorter = StyleFingerprint(feature_vector=[1.0, 0.0])
    longer = StyleFingerprint(feature_vector=[1.0, 0.0, 0.0])

    assert shorter.similarity_to(longer) == 0.0


def test_failed_similarity_reports_actionable_general_issue():
    engine = StyleTransferEngine()
    target = StyleFingerprint(
        avg_sentence_length=20.0,
        dialogue_ratio=0.2,
        rhetoric_density=1.0,
        emotion_word_density=0.01,
    )

    result = engine.check_style_consistency(
        "他说：“好。”\n\n她点头。", target, threshold=0.7
    )

    assert result["consistent"] is False, result
    assert result["issues"], result
    assert any("综合风格相似度" in issue for issue in result["issues"]), result


def test_empty_content_is_not_reported_as_consistent_style():
    engine = StyleTransferEngine()
    target = StyleFingerprint(avg_sentence_length=20.0)

    result = engine.check_style_consistency("", target, threshold=0.0)

    assert result["consistent"] is False
    assert any("正文为空" in issue for issue in result["issues"])
