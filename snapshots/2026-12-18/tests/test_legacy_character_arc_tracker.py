"""Character arc aggregation must ignore malformed entries, not fail globally."""

from __future__ import annotations

from core.character_arc_tracker import build_arc_hints, build_arc_progress


def test_malformed_trajectory_entries_do_not_abort_valid_character():
    progress = build_arc_progress(
        trajectory=[
            None,
            "bad",
            {"chapter_num": "bad", "characters": ["甲"], "state_changes": {"甲": "犹豫"}},
            {"chapter_num": 3, "characters": ["甲"], "state_changes": {"甲": "坚定"}},
        ],
        timeline=[None, {"character": "甲", "chapter_start": "bad"}],
        current_chapter=5,
    )

    assert progress["甲"]["change_count"] == 2
    assert progress["甲"]["last_change_chapter"] == 3
    assert progress["甲"]["first_chapter"] == 3


def test_non_iterable_sources_return_empty_or_valid_progress():
    progress = build_arc_progress(trajectory=None, timeline=123, current_chapter=4)

    assert progress == {}


def test_invalid_timeline_range_is_clamped_to_valid_start():
    progress = build_arc_progress(
        timeline=[{"character": "乙", "chapter_start": 4, "chapter_end": 2, "content": "经历"}],
        current_chapter=5,
    )

    rec = progress["乙"]
    assert rec["first_chapter"] == 4
    assert rec["last_chapter"] == 4
    assert rec["phases"] == [(4, 4)]


def test_negative_current_chapter_does_not_create_negative_stall():
    progress = build_arc_progress(
        trajectory=[{"chapter_num": 2, "state_changes": {"丙": "变化"}}],
        current_chapter=-1,
    )

    assert progress["丙"]["stall_chapters"] == 0
    assert build_arc_hints(progress, current_chapter=-1) == []
