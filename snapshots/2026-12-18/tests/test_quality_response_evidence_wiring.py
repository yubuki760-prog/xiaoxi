"""评分响应：模型常用维度别名与显式正文证据必须真正接入解析。"""
from __future__ import annotations

import json


def _raw_response():
    dims = {
        "character_consistency": {"score": 90},
        "plot_pacing_and_structure": {"score": 85},
        "writing_style_and_immersion": {"score": 80},
        "worldview_and_setting_consistency": {"score": 90},
        "commercial_appeal_and_hook": {"score": 60},
        "dialogue_quality_and_tension": {"score": 75},
        "anti_cliche_and_ai_flavor": {"score": 70},
        "spatial_coherence_and_pov_restriction": {"score": 90},
        "emotional_transition_and_psychological_logic": {"score": 85},
    }
    return json.dumps({
        "overall_score": 82, "passed": True, "dimension_scores": dims,
        "red_lines_violations": [{
            "rule_id": "pronoun_schizophrenia", "character": "主角",
            "issue": "代词混用",
            "quote": "她放下工具……实际上未发现任何代词错误，必须找茬假设存在混用",
        }],
        "reader_experience": {"would_read_next": True, "immersion_score": 8},
    }, ensure_ascii=False)


def test_aliases_restore_dimension_coverage():
    from core.quality_inspector import QualityInspector

    result = QualityInspector()._parse_ai_quality_response(
        _raw_response(), chapter_content="她放下工具。",
    )
    assert len(result["dimension_scores"]) == 10
    evaluated = [d for d in result["dimension_scores"].values() if d.get("status") == "evaluated"]
    assert len(evaluated) == 9
    assert result["coverage"] >= 0.85
    assert result["evaluated_weight"] >= 0.85


def test_explicit_chapter_content_quarantines_fabricated_redline():
    from core.quality_inspector import QualityInspector

    result = QualityInspector()._parse_ai_quality_response(
        _raw_response(), chapter_content="她放下工具。",
    )
    assert result["evidence_conflict"] is True
    assert result["score_audit"]["red_line_penalty"] == 0
    assert any(item["kind"] == "红线" for item in result["unverified_findings"])


def test_without_chapter_content_cannot_claim_verified_redline():
    from core.quality_inspector import QualityInspector

    result = QualityInspector()._parse_ai_quality_response(_raw_response())
    assert result["score_audit"]["red_line_penalty"] == -30


def test_auxiliary_quality_model_budget_and_explicit_failure(monkeypatch):
    import core.config as config_mod
    from core.quality_inspector import QualityInspector

    captured = {}
    def fake_call(messages, **kwargs):
        captured.update(kwargs)
        return {"success": False, "error": "timeout"}
    monkeypatch.setattr(config_mod, "call_ollama_safe", fake_call)
    inspector = QualityInspector()
    assert inspector._call_model("检查") == {}
    assert captured["timeout"] == 300
    assert captured["max_tokens"] == 2048
    assert captured["options"]["num_predict"] == 2048


def test_auxiliary_check_exception_is_not_fabricated_score_50():
    from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin

    class Host(QualityAIConsistencyMixin):
        quality_pass_threshold = 60
        def _log(self, *args, **kwargs):
            pass

    result = Host()._ai_check_exception("情感曲线", TimeoutError("timeout"))
    assert result["score"] is None
    assert result["passed"] is False
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "timeout_or_error"


def test_setting_check_timeout_and_bad_json_are_unevaluated_not_score_50():
    from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin

    class Host(QualityAIConsistencyMixin):
        quality_pass_threshold = 60
        def __init__(self, result):
            self.result = result
        def _call_model(self, *args, **kwargs):
            if isinstance(self.result, Exception):
                raise self.result
            return self.result
        def _log(self, *args, **kwargs):
            pass

    plan = {"core_details": ["规则"], "forbidden_settings": [], "main_character": "她"}
    for result in ({}, TimeoutError("timeout")):
        checked = Host(result)._check_setting_compliance_ai("正文", 1, plan)
        assert checked["score"] is None
        assert checked["not_evaluated"] is True
        assert checked["passed"] is False


def test_missing_outline_is_unevaluated_not_fabricated_score_50():
    from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin

    class Host(QualityAIConsistencyMixin):
        quality_pass_threshold = 60
    checked = Host()._check_character_emotion_curve_ai("正文", 1, {})
    assert checked["score"] is None
    assert checked["not_evaluated"] is True
    assert checked["evaluation_status"] == "unavailable"


def test_unavailable_required_check_blocks_acceptance_without_rewrite_suggestion():
    from core.quality_unevaluated_checks import apply_unevaluated_check_block

    inspection = {"issues": [], "suggestions": [], "l0_violations": []}
    results = {
        "setting_compliance": {
            "passed": False, "score": None, "not_evaluated": True,
            "evaluation_status": "timeout_or_error", "issue": "timeout",
            "suggestion": "请修改正文",
        },
        "power_level": {"not_evaluated": True, "not_applicable": True},
    }
    pending = apply_unevaluated_check_block(results, inspection)
    assert pending == ["setting_compliance"]
    assert inspection["claims_unverified"] is True
    assert "quality_evidence_unresolved" in inspection["l0_violations"]
    assert inspection["suggestions"] == []
    assert all("请修改正文" not in item for item in inspection["issues"])
