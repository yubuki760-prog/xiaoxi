"""旧检查项 envelope 的缺分、NA、异常与 LLM 十维覆盖测试。"""
from core.quality_check_envelope import apply_check_envelope, apply_comprehensive_envelope


def test_missing_outline_50_is_suppressed_and_counted_unverified():
    inspection = {
        "scores": {"character_emotion": 50},
        "checks": {"character_emotion": {
            "score": 50, "is_exception": True, "not_evaluated": True,
        }},
        "passed": False,
    }
    apply_check_envelope(inspection)
    assert inspection["overall_score"] is None
    assert inspection["coverage"] == 0.0
    assert inspection["scores"] == {}
    assert "character_emotion" in inspection["unverifiable_checks"]
    assert len(inspection["unverifiable_checks"]) > 1
    assert inspection["score_suppressed_from"] == {"character_emotion": 50}


def test_applicable_weights_exclude_not_applicable_and_missing_ai_is_unverified():
    inspection = {
        "scores": {"word_count": 100, "growth": 100},
        "checks": {
            "word_count": {"score": 100, "passed": True},
            "growth": {"score": 100, "evaluation_status": "not_applicable"},
        },
        "not_evaluated": [{"check": "style", "reason": "model unavailable"}],
        "passed": True,
    }
    apply_check_envelope(inspection)
    assert inspection["scores"] == {"word_count": 100}
    assert inspection["total_weight"] == 0.96
    assert inspection["coverage"] == round(0.06 / 0.96, 4)
    assert "style" in inspection["unverifiable_checks"]
    apply_comprehensive_envelope(inspection)
    assert inspection["passed"] is False
    assert inspection["quality_status"] == "partial"
    assert inspection["overall_score"] == 100.0


def test_no_scores_at_all_is_unverified_not_zero_or_80():
    inspection = {"scores": {}, "checks": {}, "passed": True}
    apply_check_envelope(inspection)
    apply_comprehensive_envelope(inspection)
    assert inspection["overall_score"] is None
    assert inspection["quality_status"] == "unverified"
    assert inspection["passed"] is False


def test_valid_llm_dimensions_replace_check_scope_but_low_coverage_blocks():
    dimensions = {"character_consistency": {"score": 80, "weight": 0.1} for _ in range(7)}
    inspection = {
        "scores": {"word_count": 100}, "checks": {"word_count": {"score": 100}},
        "passed": True,
        "ai_analysis": {
            "overall_score": 80, "dimension_scores": dimensions,
            "coverage": 0.7, "score_basis": "partial", "unverified": [],
        },
    }
    apply_check_envelope(inspection)
    apply_comprehensive_envelope(inspection)
    assert inspection["overall_score"] == 80
    assert inspection["score_scope"] == "canonical_llm_literary_dimensions"
    assert inspection["quality_status"] == "passed"


def test_narrow_world_check_is_not_promoted_to_literary_dimension():
    from core.quality_check_envelope import promote_equivalent_check_dimensions

    inspection = {
        "source_hash": "abc",
        "dimension_scores": {"worldbuilding_and_lore": {"score": None, "status": "not_evaluated"}},
        "checks": {"world": {"score": 88, "ai_analysis": {"is_consistent": True, "score": 88}}},
    }
    promoted = promote_equivalent_check_dimensions(inspection)
    assert promoted == []
    assert inspection["dimension_scores"]["worldbuilding_and_lore"]["score"] is None


def test_equivalent_same_hash_check_can_promote_with_source_audit():
    from core.quality_check_envelope import promote_equivalent_check_dimensions

    inspection = {
        "source_hash": "abc",
        "dimension_scores": {"worldbuilding_and_lore": {"score": None, "status": "not_evaluated"}},
        "checks": {"world": {
            "score": 88,
            "source_hash": "abc",
            "dimension_equivalence": {
                "target": "worldbuilding_and_lore", "scope": "full_world_and_lore_review",
            },
        }},
    }
    promoted = promote_equivalent_check_dimensions(inspection)
    assert promoted == ["worldbuilding_and_lore"]
    dim = inspection["dimension_scores"]["worldbuilding_and_lore"]
    assert dim["score"] == 88 and dim["status"] == "evaluated"
    assert dim["source_check"] == "world" and dim["source_hash"] == "abc"


def test_comprehensive_evidence_conflict_cannot_pass_even_with_high_score():
    inspection = {
        "scores": {"word_count": 100}, "checks": {"word_count": {"score": 100}},
        "passed": True,
        "ai_analysis": {
            "overall_score": 85, "score": 85,
            "dimension_scores": {"character_consistency": {"score": 85}},
            "coverage": 0.9, "score_basis": "partial", "unverified": [],
            "evidence_conflict": True,
            "unverified_findings": [{"kind": "红线", "quote": "虚构引文"}],
            "issues": [], "suggestions": [],
        },
    }
    apply_check_envelope(inspection)
    apply_comprehensive_envelope(inspection)
    assert inspection["passed"] is False
    assert inspection["quality_status"] == "needs_review"
    assert inspection["evidence_conflict"] is True
    assert inspection["unverified_findings"][0]["quote"] == "虚构引文"
    from core.quality_envelope import persisted_quality_values

    persisted = persisted_quality_values(inspection, False, 76, "needs_review")
    assert persisted["evidence_conflict"] is True
    assert persisted["unverified_findings"][0]["quote"] == "虚构引文"


def test_evidence_conflict_survives_invalid_comprehensive_score():
    inspection = {
        "scores": {"word_count": 100}, "checks": {"word_count": {"score": 100}},
        "passed": True,
        "ai_analysis": {
            "overall_score": None, "dimension_scores": {},
            "evidence_conflict": True,
            "unverified_findings": [{"kind": "红线", "quote": "不存在的原文"}],
        },
    }
    apply_check_envelope(inspection)
    apply_comprehensive_envelope(inspection)
    assert inspection["evidence_conflict"] is True
    assert inspection["quality_status"] == "needs_review"
    assert inspection["passed"] is False


def test_silent_missing_checks_cannot_shrink_denominator():
    inspection = {
        "scores": {"word_count": 100},
        "checks": {"word_count": {"score": 100}},
        "not_applicable_checks": ["genre", "character", "character_emotion", "world",
                                  "growth", "foreshadowing", "lore_revelation",
                                  "power_level", "opening_quality", "setting_compliance",
                                  "scene_structure"],
        "passed": True,
    }
    apply_check_envelope(inspection)
    assert inspection["coverage"] == round(0.06 / 0.14, 4)
    assert inspection["total_weight"] == 0.06 + 0.08
    assert "style" in inspection["unverifiable_checks"]

def test_not_applicable_check_does_not_evaluate_opening_applicability(monkeypatch):
    import core.quality_check_envelope_support as support

    def fail_if_opening_checked(inspection):
        raise AssertionError("已判不适用的检查不应再计算开篇适用性")

    monkeypatch.setattr(support, "_opening_quality_applicable", fail_if_opening_checked)
    state = support.CheckScoreState(scores={"opening_quality": 80})
    inspection = {
        "scores": {"opening_quality": 80},
        "checks": {"opening_quality": {"evaluation_status": "not_applicable"}},
    }

    support.apply_registered_check(inspection, "opening_quality", 0.06, {}, state)

    assert state.total_weight == 0.0
    assert state.scores == {}
    assert state.suppressed == {"opening_quality": 80}


def test_llm_error_with_fixed_50_does_not_become_overall_score():
    inspection = {
        "scores": {"character": 50, "world": 50},
        "checks": {
            "character": {"score": 50, "is_exception": True},
            "world": {"score": 50, "is_exception": True},
        },
        "ai_analysis": {"overall_score": 63, "score": 63},
        "passed": True,
    }
    apply_check_envelope(inspection)
    apply_comprehensive_envelope(inspection)
    assert inspection["overall_score"] is None
    assert inspection["coverage"] == 0.0
    assert inspection["quality_status"] == "unverified"
