"""Fallback counters must remain accurate when worker threads report together."""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from core import fallback_trace


@pytest.mark.allow_quiet_fallback(reason="本用例专门验证 fallback_trace 并发计数，不是业务吞错")
def test_parallel_notes_do_not_lose_counts(monkeypatch):
    monkeypatch.setattr(fallback_trace, "_counts", {})
    monkeypatch.setattr(fallback_trace, "_emit", lambda *_args: None)
    workers = 8
    per_worker = 1000
    old_interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-9)
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(
                pool.map(
                    lambda _i: [
                        fallback_trace.note_quiet_fallback("parallel_context")
                        for _ in range(per_worker)
                    ],
                    range(workers),
                )
            )
    finally:
        sys.setswitchinterval(old_interval)

    assert fallback_trace.get_fallback_stats()["parallel_context"] == workers * per_worker


def test_stats_snapshot_does_not_share_counter_dict(monkeypatch):
    counts = {"ctx": 3}
    monkeypatch.setattr(fallback_trace, "_counts", counts)

    stats = fallback_trace.get_fallback_stats()
    stats["ctx"] = 99
    stats["new"] = 1

    assert fallback_trace.get_fallback_stats() == {"ctx": 3}


@pytest.mark.allow_quiet_fallback(reason="本用例验证章节边界降级会进入统一留痕")
def test_arc_prompt_invalid_chapter_traces_missing_next_boundary(monkeypatch):
    from core.plot_arc_generator import PlotArcGenerator

    monkeypatch.setattr(fallback_trace, "_counts", {})
    monkeypatch.setattr(fallback_trace, "_emit", lambda *_args: None)
    generator = object.__new__(PlotArcGenerator)
    def no_op(*_args, **_kwargs):
        return None

    for name in (
        "_bc_identity", "_bc_opening_guide", "_bc_prev_context",
        "_bc_chapter_context", "_bc_arc_and_events", "_bc_current_beat",
        "_bc_foreshadow", "_bc_tail",
    ):
        monkeypatch.setattr(generator, name, no_op)
    monkeypatch.setattr(generator, "_bc_lead", lambda *_args: False)
    monkeypatch.setattr(generator, "_bc_cur_ch", lambda _plan: 1)
    monkeypatch.setattr(generator, "_bc_arc_state", lambda _arc, _chapter: {})

    prompt = generator._build_continuation_prompt(
        task_plan={"chapter_num": "invalid"}, arc_outline={},
        existing_content="", remaining_events=[], target_words=2000,
        previous_context="", iteration=1,
    )

    assert isinstance(prompt, str)
    stats = fallback_trace.get_fallback_stats()
    assert stats["plot_arc_generator._build_continuation_prompt.next_chapter_boundary"] == 1
