"""Quality aggregates must remain finite and preserve issue text."""

from __future__ import annotations

import math

from core.writing_quality_tracker import WritingQualityTracker


def test_non_finite_scores_do_not_poison_average_or_bands():
    tracker = WritingQualityTracker()
    tracker.record_chapter(1, 90)
    tracker.record_chapter(2, float("nan"))
    tracker.record_chapter(3, float("inf"))

    report = tracker.get_quality_report()

    assert math.isfinite(report["summary"]["average_score"])
    assert report["summary"]["total_chapters"] == 3
    assert sum(report["summary"]["band_distribution"].values()) == 3
    assert 0.0 <= report["summary"]["pass_rate"] <= 1.0


def test_string_issues_are_not_split_into_characters():
    tracker = WritingQualityTracker()

    tracker.record_chapter(1, 40, issues="人物动机不连贯")

    suggestions = tracker.get_improvement_suggestions()
    assert suggestions["focus_dimensions"] == ["人物动机不连贯"]


def test_non_list_issue_containers_are_ignored():
    tracker = WritingQualityTracker()

    tracker.record_chapter(1, 40, issues={"unexpected": "mapping"})

    suggestions = tracker.get_improvement_suggestions()
    assert suggestions["focus_dimensions"] == []


# GI-20261216-223427：同进程切换作品/任务，同章号记录不得互相覆盖统计与预警
def test_quality_records_are_scoped_per_task():
    tracker = WritingQualityTracker()
    tracker.record_chapter_quality(1, {"overall_score": 40, "issues": ["项目A低分"]}, task_id="proj-a")
    tracker.record_chapter_quality(1, {"overall_score": 95, "issues": []}, task_id="proj-b")

    a = tracker.get_quality_report(task_id="proj-a")["summary"]
    b = tracker.get_quality_report(task_id="proj-b")["summary"]

    assert a["total_chapters"] == 1
    assert a["average_score"] == 40
    assert a["pass_rate"] == 0
    assert b["total_chapters"] == 1
    assert b["average_score"] == 95

    # 默认报告跟随最近写入的项目，而不是把两本书混算成 1 章覆盖
    latest = tracker.get_quality_report()["summary"]
    assert latest["total_chapters"] == 1
    assert latest["average_score"] == 95
    assert tracker.get_improvement_suggestions(task_id="proj-a")["focus_dimensions"] == ["项目A低分"]
    assert tracker.get_improvement_suggestions(task_id="proj-b") == {}
