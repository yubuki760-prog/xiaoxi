"""Task 10：节拍优先、滚动章界、超大章复检与弱钩子元数据。"""

from __future__ import annotations

import random

from core.smart_chapter_splitter import ChapterSplit, SmartChapterSplitter


def test_next_target_rolls_from_previous_actual_break() -> None:
    splitter = SmartChapterSplitter(words_per_chapter=3000)
    targets: list[int] = []

    def fake_break(content, target_pos, **kwargs):
        targets.append(target_pos)
        return (2000 if len(targets) == 1 else target_pos), "forced"

    splitter.find_natural_break = fake_break  # type: ignore[method-assign]
    content = "字" * 9000
    splits = splitter.split_into_chapters(content, target_count=3)

    assert targets[:2] == [3000, 5000]
    assert [s.start_pos for s in splits] == [0, 2000, 5000]
    assert all(s.start_pos < s.end_pos for s in splits)


def test_distant_high_priority_beat_beats_near_paragraph_break() -> None:
    splitter = SmartChapterSplitter(words_per_chapter=3000)
    content = "甲" * 2197 + "。\n\n"
    beat_pos = len(content)
    content += "乙" * 747 + "。\n\n"
    near_pos = len(content)
    content += "丙" * 4000

    assert beat_pos == 2200
    assert near_pos == 2950
    selected, selected_type = splitter.find_natural_break(
        content, 3000, search_range=800, priority_breaks=[beat_pos],
    )
    assert (selected, selected_type) == (beat_pos, "beat_boundary")
    splits = splitter.split_into_chapters(content, target_count=2, priority_breaks=[beat_pos])
    assert any(s.end_pos == beat_pos and s.end_type == "beat_boundary" for s in splits)
    assert all(s.start_pos < s.end_pos for s in splits)


def test_oversized_chapters_are_rechecked_until_within_limit() -> None:
    splitter = SmartChapterSplitter(words_per_chapter=2000)
    content = "字" * 12000
    original = ChapterSplit(0, 0, len(content), len(content), "full", False)

    splits = splitter._balance_chapters(content, [original])

    assert len(splits) == 4
    assert all(0 < s.word_count <= splitter.exaggeration_limit for s in splits)
    assert [s.start_pos for s in splits] == [0, 3000, 6000, 9000]
    assert splits[-1].end_pos == len(content)


def test_hook_uses_final_sentence_not_earlier_weak_contrast_word() -> None:
    splitter = SmartChapterSplitter()
    assert splitter._check_end_has_hook("他突然停下。\n\n门外传来脚步声，究竟是谁？") is True
    assert splitter._check_end_has_hook("他虽然很疲惫，但还是睡了。\n\n第二天一切正常。") is False
    assert splitter._check_end_has_hook("他推开门，突然停住。") is True


def test_random_text_never_dead_loops_or_breaks_contiguity() -> None:
    rng = random.Random(20261204)
    splitter = SmartChapterSplitter(words_per_chapter=200)
    for length in range(1, 501):
        content = "".join(rng.choice("甲乙丙。！？\n ") for _ in range(length))
        for count in (2, 3, 8):
            splits = splitter.split_into_chapters(content, target_count=count)
            assert splits
            assert splits[0].start_pos == 0
            assert splits[-1].end_pos == length
            assert all(s.start_pos < s.end_pos for s in splits), (length, count, splits)
            assert all(a.end_pos == b.start_pos for a, b in zip(splits, splits[1:]))
            assert [s.chapter_index for s in splits] == list(range(len(splits)))
