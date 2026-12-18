# -*- coding: utf-8 -*-
"""D：F9 超发前置（run10 超发浪费约 4 章 token）。

修复：分章规划阶段就把弧 chapter_span 裁剪到请求区间 [start, end]，
区间外弧直接跳过生成（旧实现只在落盘处拦截，生成 token 已浪费）。
"""
from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin, _clamp_arc_to_range


class _FakeOutlineManager:
    def get_outline(self, task_id):
        return {}


class _FakeArcGen:
    def __init__(self):
        self.seen_spans = []
        self.seen_targets = []

    def from_outline_manager(self, outline, volume_num=1):
        return [{"title": "弧1", "chapter_span": [1, 6]}]

    def generate_plot_arc(self, task_plan, arc_outline, start_chapter_num,
                          target_total_words=None, previous_context=""):
        self.seen_spans.append(list(arc_outline.get("chapter_span") or []))
        self.seen_targets.append(target_total_words)
        return SimpleNamespace(
            success=True,
            chapters=["正文"],
            chapter_splits=[{"chapter_num": 1, "word_count": 100}],
            quality_score=80,
        )


def _ctl():
    ctl = object.__new__(AIControllerHelperMixin)
    ctl.outline_manager = _FakeOutlineManager()
    ctl.plot_arc_generator = _FakeArcGen()
    ctl.chapter_generator = SimpleNamespace(
        _safe_save_chapter=lambda *a, **k: {"filepath": "x.md"}
    )
    ctl.progress_tracker = SimpleNamespace(update_progress=lambda **k: None)
    ctl._log = lambda *a, **k: None
    ctl._post_chapter_success = lambda *a, **k: {"chapter": 1, "success": True, "final_score": 80}
    ctl._batch_finalize = lambda *a, **k: {"action": "chat", "explanation": "ok"}
    return ctl


class TestRangeClampPlanning:
    def test_single_chapter_range_does_not_enter_multi_beat_flow(self, monkeypatch):
        import core.ai_controller_helpers as h
        monkeypatch.setattr(h.config, "PLOT_FLOW_ENGINE_ENABLED", True, raising=False)
        ctl = _ctl()
        flow_calls = []

        class _Flow:
            def __init__(self, **kwargs):
                flow_calls.append(kwargs)

        monkeypatch.setattr("core.plot_flow_session.PlotFlowSession", _Flow)
        plan = {"task_id": "t", "volume_num": 1, "words_per_chapter": 2500, "project_dir": ""}
        ctl._generate_chapters_by_arc(plan, 1, 1)
        assert flow_calls == []
        assert ctl.plot_arc_generator.seen_targets == [2500]

    def test_flow_target_is_limited_to_requested_chapter_count(self):
        from core.plot_flow_session import PlotFlowSession

        session = object.__new__(PlotFlowSession)
        session._start = 2
        session._end = 3
        session._arcs = [{"chapter_span": [1, 10]}]
        session._task_plan = {"words_per_chapter": 2500}
        assert session._estimate_target() == 5000
        session._end = 11
        assert session._estimate_target() == 25000


    def test_clamp_arc_span_to_range(self):
        clamped = _clamp_arc_to_range({"chapter_span": [1, 6]}, 1, 2)
        assert clamped is not None and clamped["chapter_span"] == [1, 2]

    def test_clamp_no_overlap_returns_none(self):
        assert _clamp_arc_to_range({"chapter_span": [5, 8]}, 1, 2) is None

    def test_single_chapter_range_passes_word_budget_before_generate(self, monkeypatch):
        import core.ai_controller_helpers as h
        monkeypatch.setattr(h.config, "PLOT_FLOW_ENGINE_ENABLED", False, raising=False)
        ctl = _ctl()
        plan = {"task_id": "t", "volume_num": 1, "words_per_chapter": 2500, "project_dir": ""}
        ctl._generate_chapters_by_arc(plan, 1, 1)
        assert ctl.plot_arc_generator.seen_targets == [2500]

    def test_planning_clamps_before_generate(self, monkeypatch):
        import core.ai_controller_helpers as h
        monkeypatch.setattr(h.config, "PLOT_FLOW_ENGINE_ENABLED", False, raising=False)
        ctl = _ctl()
        ctl._generate_chapters_by_arc({"task_id": "t", "volume_num": 1}, 1, 2)
        # 关键断言：生成调用收到的弧跨度已被裁到 [1,2]，而不是原始 [1,6]
        assert ctl.plot_arc_generator.seen_spans == [[1, 2]]
