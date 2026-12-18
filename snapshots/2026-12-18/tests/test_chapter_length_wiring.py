"""章节篇幅目标在生成预期与 fallback 质检中的真实接线。"""

import json
from pathlib import Path


def test_identity_conflict_blocks_formal_generation_before_outline_gate():
    import types

    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    plan = {
        "identity_conflict": True,
        "identity_conflict_detail": {"field": "protagonist_name", "values": ["林越", "沈知微"]},
    }
    stub = types.SimpleNamespace()
    # 拆分后 _ghc_load_and_gate 先走 _story_contract_abort；绑定真实现（纯 plan 逻辑），不重造桩
    stub._story_contract_abort = types.MethodType(
        ChapterGenerationPipelineMixin._story_contract_abort, stub,
    )
    result = ChapterGenerationPipelineMixin._ghc_load_and_gate(
        stub, "t", 2, plan, object(),
    )
    assert result["abort"]["error_type"] == "identity_conflict"
    assert result["abort"]["identity_conflict"]["values"] == ["林越", "沈知微"]


def test_length_target_derives_from_project_total_and_story_contract(tmp_path: Path) -> None:
    from core.chapter_length_audit import length_bands_for_task, target_words_for_task

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "title": "卡组时代", "total_words": 60000, "chapter_count": 20,
    }), encoding="utf-8")
    plan = {"project_dir": str(tmp_path)}
    assert target_words_for_task(plan) == 3000
    assert length_bands_for_task(plan)["target"] == [2400, 4200]

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "story_contract": {"scope": {"target_total": 48000, "chapter_count": 16}},
    }), encoding="utf-8")
    assert target_words_for_task(plan) == 3000


def test_generation_expected_words_uses_project_total(tmp_path: Path, monkeypatch) -> None:
    import types

    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "total_words": 60000, "chapter_count": 20,
    }), encoding="utf-8")
    host = types.SimpleNamespace()
    host._should_split_chapter = lambda _words: False
    host._log = lambda *args, **kwargs: None
    host._ghc_call_model_with_dynamic_options = lambda *args: "正文"
    plan = {"project_dir": str(tmp_path)}
    result = ChapterGenerationPipelineMixin._ghc_call_llm(host, 1, plan, "prompt", False)
    assert result["expected_words"] == 3000


def test_chapter_generation_context_fits_long_rewrite_prompt_and_output(tmp_path: Path) -> None:
    import types

    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    captured = {}
    host = types.SimpleNamespace()
    host._should_split_chapter = lambda _words: False
    host._log = lambda *args, **kwargs: None

    def capture(_prompt, _plan, options):
        captured.update(options)
        return "她核对编号并提出反证。" * 120

    host._ghc_call_model_with_dynamic_options = capture
    plan = {"project_dir": str(tmp_path), "_quality_candidate_draft": True}
    ChapterGenerationPipelineMixin._ghc_call_llm(host, 3, plan, "长提示", False)

    assert captured["num_ctx"] >= 32000
    assert captured["num_ctx"] > 14423 + 1961


def test_fallback_quality_reports_short_against_project_target() -> None:
    import types

    from core.chapter_generation_quality_mixin import ChapterQualityCheckMixin

    host = types.SimpleNamespace(_log=lambda *args, **kwargs: None)
    content = "他走进训练馆，开始核对第一轮比赛的数据。" * 40
    result = ChapterQualityCheckMixin._fallback_quality_check(
        host, content, 1, {"words_per_chapter": 3000},
    )
    length = result["length_audit"]
    assert length["target_range"] == [2400, 4200]
    assert length["status"] in {"severe_short", "below_target"}
    assert length["requires_revision"] is True
    assert any("2400" in issue or "篇幅" in issue for issue in result["issues"])


def test_gateway_length_audit_reconciles_legacy_word_count_evidence() -> None:
    from core.chapter_text_audit import extend_quality_text_findings

    inspection = {
        "checks": {"word_count": {
            "actual": 2079, "required_min": 1000, "required_max": 4000,
            "within_target": True, "range_status": "within_target",
            "passed": True, "score": 100,
        }},
        "scores": {"word_count": 100},
    }
    issues = []
    report = extend_quality_text_findings(
        inspection, issues, "字" * 1610, chapter=1, project_dir="",
        task_plan={"words_per_chapter": 3000},
    )

    assert report["length"]["status"] == "severe_short"
    word_count = inspection["checks"]["word_count"]
    assert word_count["actual"] == 1610
    assert word_count["required_min"] == 2400
    assert word_count["required_max"] == 4200
    assert word_count["within_target"] is False
    assert word_count["range_status"] == "severe_short"
    assert word_count["target_source"] == "task_or_project_plan"
    assert any("severe_short" in item for item in issues)


def test_gateway_length_sync_requires_explicit_task_or_project_target(tmp_path) -> None:
    from core.chapter_text_audit import extend_quality_text_findings

    inspection = {"checks": {"word_count": {
        "actual": 2079, "required_min": 1000, "range_status": "within_target",
    }}}
    extend_quality_text_findings(
        inspection, [], "字" * 1610, chapter=1, project_dir=str(tmp_path),
        task_plan={},
    )

    word_count = inspection["checks"]["word_count"]
    assert word_count["actual"] == 2079
    assert word_count["required_min"] == 1000
    assert "target_source" not in word_count
