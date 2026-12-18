"""Few-shot intent output must not turn malformed confidence into certainty."""

from __future__ import annotations

import json

import pytest

from core.intent_classifier_fewshot import FewShotIntentClassifier


@pytest.fixture
def classifier(monkeypatch):
    monkeypatch.setattr(
        "core.intent_classifier_fewshot.llm_chat_safe",
        lambda *_args, **_kwargs: {
            "success": True,
            "content": json.dumps(
                {"intent": "chapter_writing", "confidence": float("nan")}
            ),
        },
    )
    return FewShotIntentClassifier()


def test_nan_confidence_does_not_become_one(classifier):
    scores = classifier.classify("写第一章")

    assert scores["chapter_writing"] == 0.0


def test_non_object_json_falls_back_without_attribute_error(monkeypatch):
    monkeypatch.setattr(
        "core.intent_classifier_fewshot.llm_chat_safe",
        lambda *_args, **_kwargs: {
            "success": True,
            "content": '["chapter_writing", 0.9]',
        },
    )
    classifier = FewShotIntentClassifier()

    scores = classifier.classify("写第一章")

    assert set(scores) == set(classifier.INTENTS)
    assert all(isinstance(score, (int, float)) and score >= 0 for score in scores.values())
    assert sum(scores.values()) > 0
