# -*- coding: utf-8 -*-
"""WritingQualityTracker 质量追踪聚合链路接线护栏（红相先行，2026-10-07）。

断点背景：quality_inspector 质检收尾处以 `hasattr(wqt, 'record_chapter_quality')`
守卫调用一个不存在的方法，守卫恒 False 静默跳过——
  1) record_chapter 活代码零调用方（写侧断链）；
  2) get_quality_report() 永远 idle，ai_controller 质量追踪摘要永不显示（读侧饿死）。

打地鼠标注：
  - 在 quality_inspector 里另起旁路直写 tracker._records = 红（必须走 record_chapter_quality）；
  - 保留 hasattr 静默守卫吞掉断链 = 红（方法必须真实存在并被调用）；
  - record_chapter_quality 内部绕过 record_chapter 另写存储 = 红（record_chapter 必须是唯一写入口）。
"""
import inspect

import core.quality_inspector as qi_mod
from core.writing_quality_tracker import WritingQualityTracker


# ---------------------------------------------------------------------------
# 1. 结构化入口：质检结果 → 聚合报告
# ---------------------------------------------------------------------------
def test_record_chapter_quality_feeds_aggregate_report():
    wqt = WritingQualityTracker()
    wqt.record_chapter_quality(
        chapter_num=1,
        quality_result={"overall_score": 75, "issues": ["节奏拖沓"]},
        task_id="t-1",
    )
    wqt.record_chapter_quality(
        chapter_num=2,
        quality_result={"overall_score": 40, "issues": ["设定矛盾", "节奏拖沓"]},
        task_id="t-1",
    )

    report = wqt.get_quality_report()
    s = report["summary"]
    assert s["status"] == "active", "写入后报告必须 active（读侧 ai_controller 依赖此状态）"
    assert s["total_chapters"] == 2
    assert s["average_score"] == 57.5
    assert s["pass_rate"] == 0.5
    assert any("低分" in a for a in report["alerts"]), "低分章节必须进预警"

    sug = wqt.get_improvement_suggestions()
    assert "节奏拖沓" in sug.get("focus_dimensions", []), "高频问题必须成为聚焦维度"


# ---------------------------------------------------------------------------
# 2. record_chapter 必须是唯一写入口（锁死"活代码无调用方"复发）
# ---------------------------------------------------------------------------
def test_record_chapter_quality_delegates_to_record_chapter():
    wqt = WritingQualityTracker()
    calls = []
    orig = wqt.record_chapter

    def spy(chapter_num, score, issues=None):
        calls.append((chapter_num, score, issues))
        return orig(chapter_num, score, issues)

    wqt.record_chapter = spy
    wqt.record_chapter_quality(
        chapter_num=7,
        quality_result={"overall_score": 88, "issues": ["x", "y"]},
        task_id="t-9",
    )
    assert calls == [(7, 88.0, ["x", "y"])], (
        f"record_chapter_quality 必须委托 record_chapter(chapter_num, score, issues)，实际: {calls}"
    )


# ---------------------------------------------------------------------------
# 3. 接入点锁定：quality_inspector 必须真实调用、不得静默守卫吞掉
# ---------------------------------------------------------------------------
def test_quality_inspector_wired_without_silent_guard():
    src = inspect.getsource(qi_mod)
    assert ".record_chapter_quality(" in src, (
        "质检收尾必须调用 writing_quality_tracker.record_chapter_quality（聚合链路接线）"
    )
    assert "hasattr(wqt, 'record_chapter_quality')" not in src, (
        "禁止 hasattr 静默守卫吞掉断链：方法缺失必须暴露为异常，不得静默跳过（打地鼠标注）"
    )
