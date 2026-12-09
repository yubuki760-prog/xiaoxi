"""WP-REPORT/WP-METRIC：报告同源、hash 过期、字数与未评估分离、tracker 隔离。"""
from __future__ import annotations

from core.chapter_persistence_subscriber import build_quality_report_md, quality_report_sections
from core.quality_context_assembler import mark_report_stale, report_source_metadata


def test_json_and_markdown_use_same_issue_warning_and_unevaluated_sections():
    quality = {
        "passed": True,
        "overall_score": 81,
        "issues": ["角色列表为空"],
        "warnings": ["篇幅偏离参考区间"],
        "unverifiable_checks": ["world"],
        "not_evaluated": [{"check": "foreshadowing", "reason": "timeout"}],
        "coverage": {"status": "partial", "examined_ranges": [[0, 5000]], "total_chars": 8000},
        "source_hash": "a" * 64,
    }
    sections = quality_report_sections(quality)
    md = build_quality_report_md(3, "章名", quality, [])

    assert sections["hard_failures"] == []
    assert sections["warnings"] == ["篇幅偏离参考区间"]
    assert any("角色列表为空" in item for item in sections["unevaluated"])
    assert any("foreshadowing" in item for item in sections["unevaluated"])
    assert "角色列表为空" in md
    assert "篇幅偏离参考区间" in md
    assert "未评估" in md and "world" in md and "foreshadowing" in md
    assert "部分未评估" in md
    assert "未发现重大问题" not in md


def test_word_count_range_is_fact_independent_of_pass_threshold():
    from core.quality_inspector import QualityInspector

    inspector = object.__new__(QualityInspector)
    inspector.quality_pass_threshold = 60
    result = inspector._check_word_count("字" * 4737, {"min": 1000, "max": 4000})

    assert result["actual"] == 4737
    assert result["within_target"] is False
    assert result["range_status"] == "above_target"
    assert result["passed"] is True
    assert result["hard_failure"] is False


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


def test_recovery_hash_state_distinguishes_missing_legacy_hash_from_stale():
    from tools.recover_quality_report_evidence import _chapter_hash_state

    content = "当前正文"
    actual = __import__("hashlib").sha256(content.encode("utf-8")).hexdigest()
    assert _chapter_hash_state({"content_hash": actual}, content) == (actual, actual, True)
    recorded, current, matched = _chapter_hash_state({}, content)
    assert (recorded, current, matched) == ("", actual, False)


def test_recovery_payload_marks_missing_hash_unverifiable_not_stale(tmp_path):
    from tools.recover_quality_report_evidence import _recovery_payload

    payload = _recovery_payload(
        tmp_path / "chapter_001.json", 1, {"issues": []}, [], "", "b" * 64,
    )
    assert payload["report_status"] == "unverifiable_missing_hash"
    assert payload["hash_status"] == "missing_recorded_hash"
    assert payload["source_hash"] == ""


def test_legacy_context_gaps_are_separated_from_text_issues():
    from tools.recover_quality_report_evidence import classify_legacy_context_issues

    raw = [
        "角色列表为空，无法验证角色一致性",
        "世界观设定为空，无法验证世界观一致性",
        "伏笔列表为空，无法验证伏笔回收",
        "成长轨迹数据缺失或未启用",
        "设定覆盖率偏低 (0%)",
        "主角给自己打电话，属明显笔误",
    ]
    result = classify_legacy_context_issues(raw)

    assert len(result["issues"]) == 1 and "给自己打电话" in result["issues"][0]
    assert len(result["context_missing"]) == 5
    assert result["context_missing_count"] == 5
    assert result["raw_issues"] == raw
    assert result["classification"] == "legacy_context_missing_separated_not_rescored"


def test_recovery_payload_contains_context_gap_classification(tmp_path):
    from tools.recover_quality_report_evidence import _recovery_payload

    quality = {"score": 75, "issues": ["角色列表为空，无法验证角色一致性", "对话重复"]}
    payload = _recovery_payload(tmp_path / "c.json", 6, quality, [], "", "")

    assert payload["scores"]["issues"] == ["对话重复"]
    assert payload["scores"]["raw_issues"][0].startswith("角色列表为空")
    assert payload["context_missing_count"] == 1
    assert any("角色列表为空" in item for item in payload["sections"]["unevaluated"])


def test_recovery_payload_keeps_changed_body_stale(tmp_path):
    from tools.recover_quality_report_evidence import _recovery_payload

    payload = _recovery_payload(
        tmp_path / "chapter_001.json", 1, {"issues": []}, [], "a" * 64, "b" * 64,
    )
    assert payload["report_status"] == "stale"
    assert payload["hash_status"] == "changed"
