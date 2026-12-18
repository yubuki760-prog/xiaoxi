"""综合终审必须覆盖正文；长章分块失败不得伪装整章通过。"""
from __future__ import annotations

from core.quality_comprehensive_coverage import merge_comprehensive_chunks, review_plan


def test_chapter_under_prompt_limit_reviews_full_text():
    plan = review_plan("字" * 3569)
    assert plan["mode"] == "full"
    assert plan["ranges"] == [[0, 3569]]


def test_long_chapter_requires_chunks_not_silent_head_only():
    plan = review_plan("字" * 9000)
    assert plan["mode"] == "chunks"
    assert plan["ranges"] == []


def test_second_chunk_failure_makes_overall_partial_and_not_passed():
    result = merge_comprehensive_chunks(
        [
            {"overall_score": 88, "passed": True, "dimension_scores": {"plot": 88}},
            {"overall_score": 40, "passed": False, "is_timeout": True, "issue": "timeout"},
        ],
        [[0, 5000], [4840, 9000]], 9000,
    )
    assert result["passed"] is False
    assert result["score_basis"] == "partial_chunks"
    assert result["failed_chunks"][0]["chunk"] == 1
    assert result["text_coverage"] == 0.5
    assert result["not_evaluated"]


def test_tail_l0_and_low_score_survive_merge():
    result = merge_comprehensive_chunks(
        [
            {"overall_score": 90, "passed": True, "dimension_scores": {"plot": 90}},
            {"overall_score": 42, "passed": False, "dimension_scores": {"plot": 42},
             "l0_violations": ["continuity_hard_error"],
             "core_issues_summary": "结尾证据未取得却已知晓"},
        ],
        [[0, 5000], [4840, 9000]], 9000,
    )
    assert result["overall_score"] == 42
    assert result["passed"] is False
    assert result["l0_violations"] == ["continuity_hard_error"]
    assert "结尾证据" in result["core_issues_summary"]
    assert result["score_basis"] == "full_chunks"


def test_runtime_uses_chunks_for_long_content_and_records_ranges():
    from core.quality_inspection_runtime import run_comprehensive_analysis

    calls = []

    class Inspector:
        def _log(self, *args, **kwargs):
            pass

        def _ai_quality_check(self, content, chapter_num, task_plan, outline_data,
                              context, quality_rules, findings, **kwargs):
            calls.append(content)
            return {"overall_score": 80, "passed": True,
                    "dimension_scores": {"plot_pacing_and_structure": 80}}

    inspection = {"revision_suggestions": []}
    run_comprehensive_analysis(
        Inspector(), "段一\n\n" + "甲" * 5200 + "\n\n段二" + "乙" * 4000,
        1, {"task_id": "t"}, {}, inspection,
    )
    assert len(calls) >= 2
    assert all("审查范围说明" in call for call in calls)
    assert inspection["ai_analysis"]["examined_ranges"]


def test_all_low_dimension_scores_on_ten_point_scale_are_normalized():
    import json

    from core.quality_scoring_rules import parse_scoring_result

    ids = [
        "character_consistency", "plot_pacing_and_structure",
        "prose_and_immersion", "worldbuilding_and_lore", "commercial_hooks",
        "dialogue_and_interaction", "anti_cliche_execution",
        "spatial_and_pov_logic", "emotional_transition",
        "ai_translation_and_broadcast_tone",
    ]
    payload = {
        "overall_score": 87, "passed": True,
        "dimension_scores": {
            key: {"score": 9 if index % 3 == 0 else 10}
            for index, key in enumerate(ids)
        },
    }
    result = parse_scoring_result(json.dumps(payload, ensure_ascii=False))
    scores = result["dimension_scores"]
    assert scores["character_consistency"]["score"] == 90
    assert scores["commercial_hooks"]["score"] == 100
    assert result["score_audit"]["raw_base_score"] == 95
    assert result["coverage"] == 1.0


def test_genuinely_terrible_low_scores_are_not_inflated():
    import json

    from core.quality_scoring_rules import parse_scoring_result

    payload = {
        "overall_score": 9, "passed": False,
        "dimension_scores": {
            "character_consistency": {"score": 2},
            "plot_pacing_and_structure": {"score": 3},
            "prose_and_immersion": {"score": 4},
        },
    }
    result = parse_scoring_result(json.dumps(payload, ensure_ascii=False))
    assert result["dimension_scores"]["character_consistency"]["score"] == 2
    assert "score_scale_normalized" not in result["dimension_scores"]["character_consistency"]
    assert result["score_audit"]["raw_base_score"] == 2


def test_hundred_point_dimension_scores_are_not_rescaled():
    import json

    from core.quality_scoring_rules import parse_scoring_result

    payload = {
        "overall_score": 82, "passed": True,
        "dimension_scores": {"character_consistency": {"score": 82}},
    }
    result = parse_scoring_result(json.dumps(payload, ensure_ascii=False))
    assert result["dimension_scores"]["character_consistency"]["score"] == 82
    assert result["score_audit"]["raw_base_score"] == 82


def test_internal_reader_profile_is_not_reported_as_missing_check():
    from core.quality_enhanced_merge import merge_enhanced_scores

    inspection = {"scores": {}, "issues": [], "suggestions": []}
    merge_enhanced_scores({
        "_reader_engagement_profile_raw": {
            "overall_engagement": 0.8,
            "dimension_scores": {"tension": 0.7},
        },
        "reader_engagement": {"score": 82, "advisory": True},
    }, inspection)
    assert inspection["scores"] == {}
    assert inspection.get("not_evaluated") is None
    assert inspection["advisory_findings"][0]["check"] == "reader_engagement"
    assert inspection["advisory_findings"][0]["score"] == 82


def test_envelope_blocks_pass_when_text_coverage_partial():
    from core.quality_check_envelope import apply_comprehensive_envelope

    inspection = {
        "ai_analysis": {
            "overall_score": 88, "passed": True,
            "dimension_scores": {"plot_pacing_and_structure": 88},
            "coverage": 0.9, "evaluated_weight": 9, "total_weight": 10,
            "score_basis": "partial_chunks", "text_coverage": 0.5,
            "failed_chunks": [{"chunk": 1}],
        },
        "checks": {}, "passed": True,
    }
    result = apply_comprehensive_envelope(inspection)
    assert result["passed"] is False
    assert result["quality_status"] == "partial"
    assert result["text_coverage"] == 0.5
    assert result["failed_chunks"]
