"""AI 质检缺字段/解析失败不得默认满分；重写反馈不得跳过未评估维度。"""
from __future__ import annotations

from core.ai_controller_chat_actions_mixin import _append_name_check_feedback  # noqa: F401
from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


class _AIHarness(QualityAIConsistencyMixin):
    quality_pass_threshold = 60

    def __init__(self, result):
        self.result = result

    def _call_model(self, *_args, **_kwargs):
        return self.result

    def _robust_extract_json(self, _raw):
        return None

    def _log(self, *_args, **_kwargs):
        pass


def test_ai_parse_failure_is_unevaluated_not_100_pass():
    result = _AIHarness("not json")._ai_standard_result({})
    assert result["score"] is None
    assert result["passed"] is False
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "unverified"


def test_ai_missing_score_is_unevaluated_even_if_is_consistent_true():
    parsed = {"is_consistent": True, "issues": [], "suggestions": []}
    result = _AIHarness(parsed)._ai_standard_result(parsed)
    assert result["score"] is None
    assert result["passed"] is False
    assert result["not_evaluated"] is True


def test_unavailable_character_data_is_not_100_pass():
    harness = _AIHarness(None)
    outline = {
        "chapters": [{"chapter_num": 1}], "characters": [],
        "availability": {"characters": "unavailable"},
        "block_reasons": {"characters": "read failed"},
    }
    result = harness._check_character_consistency_ai("正文", 1, outline)
    assert result["score"] is None and result["passed"] is False
    assert result["not_evaluated"] is True


def test_missing_outline_character_check_is_unevaluated_not_50():
    result = _AIHarness(None)._check_character_consistency_ai("正文", 1, {})
    assert result["score"] is None and result["passed"] is False
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "unavailable"


def test_character_ai_missing_score_does_not_default_100():
    parsed = {"is_consistent": True, "issues": []}
    harness = _AIHarness(parsed)
    harness._parse_ai_result = lambda _raw: parsed
    outline = {"chapters": [{"chapter_num": 1}], "characters": [{"name": "林夏"}]}
    result = harness._check_character_consistency_ai("正文", 1, outline)
    assert result["score"] is None and result["passed"] is False


def test_style_missing_score_is_not_added_as_100():
    from core.quality_inspector import QualityInspector

    inspection = {"scores": {}, "checks": {}, "issues": [], "suggestions": []}
    QualityInspector._merge_style_basic_result(object(), {"passed": True}, inspection)
    assert "style" not in inspection["scores"]
    assert inspection["not_evaluated"][0]["check"] == "style"


def test_assurance_pipeline_without_scores_is_unverified(monkeypatch):
    from core.quality_assurance_pipeline import QualityAssurancePipeline

    pipeline = QualityAssurancePipeline()
    for name in (
        "_ensure_initialized", "_rac_setting_evolution", "_rac_consistency_audit",
        "_rac_reconciliation", "_rac_outline_update", "_rac_relationship_update",
        "_rac_pacing_analysis",
    ):
        monkeypatch.setattr(pipeline, name, lambda *_args, **_kwargs: None)
    result = pipeline.run_after_chapter(1, "正文", {})
    assert result.quality_score is None
    assert result.score_basis == "unverified"
    assert result.unverified_reason
    assert "未形成" in result.get_summary()


def test_emotion_non_dict_result_is_unevaluated():
    outline = {"chapters": [{"chapter_num": 1}]}
    result = _AIHarness("bad")._check_character_emotion_curve_ai("正文", 1, outline)
    assert result["score"] is None
    assert result["passed"] is False
    assert result["not_evaluated"] is True


def test_rewrite_feedback_marks_unevaluated_dimension_instead_of_skipping():
    from core.ai_controller_chat_actions_mixin import AIChatSettingMixin

    class Harness(AIChatSettingMixin):
        def _log(self, *_args, **_kwargs):
            pass

    inspection = {
        "dimension_scores": {
            "plot": {"score": None, "status": "not_evaluated", "name": "剧情"},
            "dialogue": {"score": 55, "name": "对话", "deductions": [
                {"reason": "角色声线相同", "quote": "你好"},
            ]},
        },
    }
    feedback = Harness()._extract_rewrite_feedback(inspection, 70)
    assert "剧情" in feedback and "未评估" in feedback
    assert "角色声线相同" in feedback


def test_foreshadow_non_dict_and_missing_score_not_pass():
    from core.quality_inspector import QualityInspector

    harness = _AIHarness(None)
    interpret = QualityInspector._foreshadowing_interpret_result
    assert interpret(harness, "bad")["not_evaluated"] is True
    parsed = {"is_consistent": True}
    result = interpret(harness, parsed)
    assert result["score"] is None and result["passed"] is False


def test_paragraph_average_ignores_missing_scores_and_marks_coverage():
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    class Harness(ChapterGenerationPipelineMixin):
        def _log(self, *_args, **_kwargs):
            pass

        def _ghc_rewrite_one_para(self, p_res, p_text, *_args):
            raise AssertionError("未评估段落不得触发基于低分的自动重写")

    paragraphs = [
        {"text": "已评分段落", "score": 80},
        {"text": "未评估段落"},
    ]
    content, rewrites, average, coverage = Harness()._ghc_rewrite_paragraphs(
        paragraphs, "", "主角", "",
    )
    assert content == "已评分段落\n\n未评估段落"
    assert rewrites == 0
    assert average == 80
    assert coverage == 0.5


def test_paragraph_inspection_all_missing_does_not_format_none_or_pass():
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    class Inspector:
        def inspect_paragraphs(self, *_args):
            return [{"text": "第一段"}, {"text": "第二段"}]

    class Harness(ChapterGenerationPipelineMixin):
        quality_inspector = Inspector()

        def _log(self, *_args, **_kwargs):
            pass

        def _ghc_quality_rules(self, *_args):
            return {}

    result = Harness()._ghc_inspect_quality(
        1, "正文", {}, "", "主角", "",
    )
    quality = result["quality_result"]
    assert quality["score"] is None
    assert quality["coverage"] == 0.0
    assert quality["passed"] is False
    assert quality["quality_status"] == "partial"


def test_opening_merge_with_missing_ai_score_uses_rule_only_not_70_default():
    from core.quality_opening_check_mixin import QualityOpeningCheckMixin

    result = QualityOpeningCheckMixin()._merge_opening_check_results(
        {"score": 90, "passed": True},
        {"main_issue": "AI 未评估", "not_evaluated": True},
    )
    assert result["score"] == 90
    assert result["ai_score"] is None
    assert result["coverage"] == 0.5
