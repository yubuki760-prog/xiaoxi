"""质检报告与 envelope 同源契约（AC-2）。"""
from __future__ import annotations

from core.quality_report_rendering import build_quality_report_md


def _scores() -> dict:
    return {
        "score": 82,
        "overall_score": 82,
        "passed": False,
        "quality_status": "partial",
        "coverage": 0.42,
        "score_basis": "partial",
        "issues": ["第3段视角混乱"],
        "suggestions": ["统一第三人称限制视角"],
        "unverified": [
            {"id": "plot_pacing_and_structure", "name": "剧情", "status": "not_evaluated", "reason": "LLM 超时"},
        ],
        "dimension_scores": {
            "character_consistency": {"score": 90, "status": "evaluated", "source": "llm"},
            "plot_pacing_and_structure": {
                "score": None, "status": "not_evaluated", "source": "llm",
                "unverified_reason": "LLM 超时",
            },
            "custom_new_dimension": {"score": 77, "status": "heuristic", "source": "rule"},
        },
    }


def test_report_renders_all_envelope_dimensions_and_coverage():
    md = build_quality_report_md(8, "测试章", _scores())

    assert "**综合评分**：82 / 100" in md
    assert "**评分覆盖率**：42%" in md
    assert "character_consistency" in md
    assert "：90" in md
    assert "plot_pacing_and_structure" in md
    assert "未评估" in md
    assert "LLM 超时" in md
    assert "custom_new_dimension" in md, "未知新增维度不得被丢弃"
    assert "：77" in md


def test_report_shows_issues_and_unverified_sections():
    md = build_quality_report_md(8, "测试章", _scores())

    assert "第3段视角混乱" in md
    assert "统一第三人称限制视角" in md or "建议" in md
    assert "剧情: LLM 超时" in md or "LLM 超时" in md


def test_legacy_report_without_envelope_is_marked_legacy_not_fabricated():
    md = build_quality_report_md(1, "旧章", {
        "score": 76, "overall_score": 76, "issues": [], "checks": {},
    })

    assert "legacy 映射" in md
    assert "评分覆盖率" not in md
    assert "**综合评分**：76 / 100" in md


def test_structured_findings_and_advisories_keep_evidence_and_suggestion():
    scores = _scores()
    scores["findings"] = [{
        "dimension": "dialogue", "code": "voice_similarity", "severity": "warning",
        "position": "第4段", "evidence": "两人用词和句长几乎一致",
        "issue": "角色声线未区分", "suggestion": "按身份调整措辞与节奏",
    }]
    scores["advisory_findings"] = [
        {"code": "ai_trace", "issue": "套话密度略高", "suggestion": "减少抽象总结"},
    ]
    md = build_quality_report_md(8, "测试章", scores)

    for expected in (
        "[dialogue][voice_similarity]", "第4段", "两人用词和句长几乎一致",
        "角色声线未区分", "按身份调整措辞与节奏", "提示性发现", "套话密度略高",
    ):
        assert expected in md, expected


def test_low_coverage_cannot_pass_gateway_and_artifact_keeps_envelope():
    from core.chapter_application_service import ChapterApplicationService
    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        **_scores(),
        "score": 95, "overall_score": 95, "passed": True,
        "quality_status": "passed", "coverage": 0.30,
        "score_basis": "partial", "dimension_scores": {
            "character_consistency": {"score": 95, "status": "evaluated"},
        },
        "unverified": [{"id": "plot_pacing_and_structure", "reason": "LLM 超时"}],
    }
    decision = evaluate_chapter_quality(inspection, task_plan={}, chapter=8)
    assert decision.passed is False
    assert decision.quality_status in {"needs_review", "partial"}
    assert any("覆盖率" in issue for issue in decision.mechanical_issues)

    values = ChapterApplicationService.quality_values(
        inspection, decision.passed, decision.score, decision.quality_status,
    )
    assert values["coverage"] == 0.30
    assert values["score_basis"] == "partial"
    assert values["unverified"] == inspection["unverified"]
    assert values["dimension_scores"] == inspection["dimension_scores"]
