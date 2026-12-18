"""WP-REPORT/WP-METRIC：报告同源、hash 过期、字数与未评估分离、tracker 隔离。"""
from __future__ import annotations

from core.chapter_persistence_subscriber import build_quality_report_md, quality_report_sections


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


def test_persisted_quality_keeps_all_review_evidence_fields():
    from core.quality_envelope import persisted_quality_values

    inspection = {
        "overall_score": 82, "coverage": 0.78, "score_basis": "partial",
        "text_audit": {"length": {"status": "within_target"}},
        "mechanical_issues": [{"code": "ascii_quote"}],
        "not_evaluated": [{"check": "power_level", "reason": "timeout"}],
        "l0_violations": ["quality_evidence_unresolved"],
        "claims_unverified": True,
        "unverified_findings": [{"kind": "forbidden", "quote": "缺失"}],
        "refuted_findings": [{"kind": "pronoun", "quote": "她"}],
        "special_red_flags": ["开篇身份冲突"],
        "identity_findings": [{"code": "pronoun"}],
        "state_changes": {"character_states": {"沈砚秋": {"mood": "警惕"}}},
        "score_scope": "canonical_llm_literary_dimensions",
        "_chapter_content": "不得持久化正文临时副本",
    }
    values = persisted_quality_values(inspection, False, 82, "needs_review")

    for key in ("text_audit", "mechanical_issues", "not_evaluated", "l0_violations",
                "claims_unverified", "unverified_findings", "refuted_findings",
                "special_red_flags", "identity_findings", "state_changes", "score_scope"):
        assert values[key] == inspection[key], key
    assert "_chapter_content" not in values
    assert values["score_basis"] == "partial"


def test_persisted_decision_fields_override_stale_inspection_values():
    from core.quality_envelope import persisted_quality_values

    values = persisted_quality_values(
        {"passed": False, "quality_status": "needs_review", "score": 40,
         "overall_score": 40, "text_audit": {"checked": True}},
        True, 89, "tolerated",
    )
    assert values["passed"] is True
    assert values["quality_status"] == "tolerated"
    assert values["score"] == 89
    assert values["overall_score"] == 40
    assert values["text_audit"] == {"checked": True}


def test_successful_lightweight_fallback_is_not_reported_as_full_evaluation():
    from core.quality_inspector import QualityInspector

    inspector = object.__new__(QualityInspector)
    inspector.quality_pass_threshold = 60
    inspector._build_review_windows = lambda content, findings=None: ""
    inspector._robust_extract_json = lambda raw: {
        "score": 94, "passed": True, "issues": [], "suggestions": [],
    }
    original = __import__("core.config", fromlist=["call_ollama_safe"]).call_ollama_safe
    import core.config as config
    config.call_ollama_safe = lambda *a, **k: {"content": '{"score":94}'}
    try:
        result = inspector._fallback_llm_chapter_check("正文", 1)
    finally:
        config.call_ollama_safe = original

    assert result["score"] == 94
    assert result["score_basis"] == "fallback"
    assert result["quality_degraded"] is True
    assert result["coverage"] is None
    assert result["literary_quality_verified"] is False
    assert any(item.get("id") == "comprehensive_llm_timeout" for item in result["unverified"])


def test_fallback_analysis_replaces_unscored_comprehensive_without_full_pass():
    from core.quality_check_envelope import apply_comprehensive_envelope

    inspection = {
        "passed": True, "overall_score": 94.5, "score": 94.5,
        "issues": ["原专项问题"], "suggestions": ["原专项建议"],
        "coverage": 0.7778, "dimension_scores": {"opening": 90},
        "ai_analysis": {
            "score": 72, "passed": True, "dimension_scores": {},
            "score_basis": "fallback", "coverage": None, "quality_degraded": True,
            "issues": ["设定堆砌", "节奏过快"], "suggestions": ["压缩说明"],
            "unverified": [{"id": "comprehensive_llm_timeout", "reason": "timeout"}],
        },
    }
    result = apply_comprehensive_envelope(inspection)

    assert result["overall_score"] == 72
    assert result["score"] == 72
    assert result["score_basis"] == "fallback"
    assert result["quality_degraded"] is True
    assert result["passed"] is False
    assert result["literary_quality_verified"] is False
    assert "设定堆砌" in result["issues"] and "原专项问题" in result["issues"]
    assert "压缩说明" in result["suggestions"] and "原专项建议" in result["suggestions"]
    assert any(item.get("id") == "comprehensive_llm_timeout" for item in result["unverified"])
    from core.chapter_quality_gateway import evaluate_chapter_quality

    decision = evaluate_chapter_quality(result, {}, task_plan={}, chapter=1)
    assert decision.passed is False
    assert decision.disposition.value == "retried"
    assert any("降级质检" in item for item in decision.mechanical_issues)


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
