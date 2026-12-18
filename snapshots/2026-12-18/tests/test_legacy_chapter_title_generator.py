"""Title generation must not mutate process-wide random state."""

from __future__ import annotations

import random

from core.chapter_title_generator import ChapterTitleGenerator


def test_generation_leaves_global_random_state_untouched():
    generator = ChapterTitleGenerator(log_callback=lambda *_a, **_k: None)
    content = "林川站在城门边，手中握着一封来自远方的密信，夜色里钟声响起。"
    before = random.getstate()

    first = generator.generate_titles(content, chapter_num=3, count=3, seed=42)
    after = random.getstate()

    assert first
    assert after == before


def test_same_seed_and_content_are_reproducible():
    content = "苏晚推开旧书店的门，灯光照亮了满架尘封的日记。"
    generator = ChapterTitleGenerator(log_callback=lambda *_a, **_k: None)

    first = generator.generate_titles(content, chapter_num=2, count=3, seed=7)
    second = generator.generate_titles(content, chapter_num=2, count=3, seed=7)

    assert first == second
