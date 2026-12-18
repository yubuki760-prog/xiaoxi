"""质量报告正文绑定、冲突隔离、伏笔与 finding 展示回归。"""
from __future__ import annotations

from core.quality_context_assembler import mark_report_stale, report_source_metadata


def test_report_binds_hash_and_marks_changed_body_stale():
    meta = report_source_metadata(
        chapter_num=1, source_hash="b" * 64, inspection_version="test-v1",
        context_revision="c" * 16, model="local", prompt_hash="p",
    )
    assert meta["report_status"] == "current"
    stale = mark_report_stale(meta, "d" * 64)
    assert stale["report_status"] == "stale"
    assert stale["current_source_hash"] == "d" * 64
    assert stale["source_hash"] == "b" * 64


def test_conflict_tracker_projects_have_independent_chapter_records(tmp_path):
    from core.conflict_arc_tracker import ConflictArcTracker

    first = ConflictArcTracker(state_file=tmp_path / "a" / "conflict.json", subscribe=False)
    second = ConflictArcTracker(state_file=tmp_path / "b" / "conflict.json", subscribe=False)
    first.analyze_chapter_conflict("他质问并指责对方，随后爆发激烈冲突。", 1)
    second.analyze_chapter_conflict("她独自整理花束，等待春日到来。", 1)

    assert 1 in first._records and 1 in second._records
    assert first._records[1].focal_conflict == "人际冲突"
    assert second._records[1].focal_conflict == ""
    assert first.detect_conflict_fatigue() == []
    assert second.detect_missing_escalation() == []


def test_empty_foreshadow_project_has_no_overdue_or_overload(tmp_path):
    from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager

    manager = ForeshadowingPayoffManager(state_file=tmp_path / "f.json")
    assert manager.list_seeds() == []
    assert manager.detect_overdue_seeds(10) == []
    overload = manager.detect_seed_overload()
    assert overload["is_overloaded"] is False
    assert overload["total_seeds"] == 0


def test_finding_text_preserves_prefix_position_evidence_and_suggestion():
    from core.quality_report_rendering import _finding_text

    assert _finding_text("普通告警") == "普通告警"
    assert _finding_text({}) == "未描述问题"
    assert _finding_text({"dimension": "角色", "code": "VOICE", "issue": "区分低",
        "position": "第3段", "evidence": "对话相同", "suggestion": "增加口癖"}) == (
        "[角色][VOICE] 区分低；位置：第3段；证据：对话相同；建议：增加口癖")
    assert _finding_text({"check": "voice", "type": "LOW", "description": "区分低"}) == (
        "[voice][LOW] 区分低")
    assert _finding_text({"code": "X", "issue": "仅代码无维度"}) == "仅代码无维度"
    assert _finding_text({"dimension": "D", "issue": "仅维度无代码"}) == "仅维度无代码"
