"""冲突弧线词表不得重复计分，单条坏历史不得清空其他章节。"""
from __future__ import annotations

import json

from core.conflict_arc_tracker import CONFLICT_TYPES, ConflictArcTracker, ConflictRecord


def test_conflict_keywords_are_unique():
    for words in CONFLICT_TYPES.values():
        assert len(words) == len(set(words))


def test_bad_record_is_skipped_without_dropping_valid_history(tmp_path):
    state = tmp_path / "conflict.json"
    state.write_text(json.dumps({
        "1": {
            "chapter_num": 1, "conflict_types": ["人际冲突"],
            "focal_conflict": "人际冲突", "intensity": 0.6,
        },
        "2": "bad-record",
        "3": {"chapter_num": "bad", "focal_conflict": "坏章号"},
    }), encoding="utf-8")

    tracker = ConflictArcTracker(state_file=state, subscribe=False)

    assert sorted(tracker._records) == [1, 3]
    assert tracker._records[1].focal_conflict == "人际冲突"
    assert tracker._records[3].chapter_num == 3


def test_record_from_dict_normalizes_bad_numeric_and_list_fields():
    record = ConflictRecord.from_dict({
        "chapter_num": "8",
        "conflict_types": "人际冲突",
        "intensity": "bad",
        "word_count": None,
    })

    assert record.chapter_num == 8
    assert record.conflict_types == []
    assert record.intensity == 0.4
    assert record.word_count == 0
