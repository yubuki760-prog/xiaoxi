"""情感词表不得重复计分，坏画像字段不得污染统计。"""
from __future__ import annotations

import core.emotional_arc_engine as emotion_module
from core.emotional_arc_engine import EMOTION_LEXICON, EmotionProfile


def test_emotion_keywords_are_unique_within_each_type():
    for words in EMOTION_LEXICON.values():
        assert len(words) == len(set(words))


def test_profile_from_dict_normalizes_bad_numbers_and_distribution():
    profile = EmotionProfile.from_dict({
        "chapter_num": "7", "dominant_emotion": None, "intensity": "bad",
        "tension_entry": float("nan"), "tension_exit": float("inf"),
        "distribution": ["bad"], "word_count": None,
    })

    assert profile.chapter_num == 7
    assert profile.dominant_emotion == "中性"
    assert profile.intensity == 0.5
    assert profile.tension_entry == 0.4
    assert profile.tension_exit == 0.4
    assert profile.distribution == {}
    assert profile.word_count == 0
