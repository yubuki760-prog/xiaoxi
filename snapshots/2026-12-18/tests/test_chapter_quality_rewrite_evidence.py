"""质量重写的停止审计、未评估阻断与复评状态契约。"""
from __future__ import annotations

from tests.test_arc_rewrite_loop import _ArcHost, _Generator, _Inspector, _plan


def test_two_non_improving_rewrites_stop_and_keep_audit(monkeypatch):
    from core.chapter_quality_gateway import ChapterQualityGateway

    inspector = _Inspector([40, 40, 40])
    generator = _Generator("另一版仍然有同样问题的正文")
    host = _ArcHost(inspector, generator)
    gateway = ChapterQualityGateway(
        host, _plan(), chapter=1, outline_context={}, rewrite_budget=3,
    )
    inspection = {"score": 40, "passed": False, "coverage": 1.0, "issues": ["设定缺失"]}

    _res, _content, final, failure = gateway.rewrite_from_inspection(
        {"success": True, "content": "旧稿"}, "旧稿", inspection,
    )

    assert failure is None
    assert len(generator.calls) == 2
    assert final["rewrite_stopped_reason"] == "no_improvement_after_two_rounds"
    rewrite_attempts = gateway.attempts[1:]
    assert len(rewrite_attempts) == 2
    assert all(item["previous_content_hash"] and item["feedback_hash"] for item in rewrite_attempts)
    assert all("score_delta" in item and "l0_before" in item for item in rewrite_attempts)
    assert all("coverage_before" in item and "coverage_after" in item for item in rewrite_attempts)
    assert all("issues_before" in item and "issues_after" in item for item in rewrite_attempts)
    assert rewrite_attempts[0]["coverage_before"] == 1.0
    assert rewrite_attempts[0]["issues_before"] == ["设定缺失"]

def test_terminal_tolerated_can_be_downgraded_to_needs_review(tmp_path):
    from core.revision_quality_reevaluation import reevaluate_accepted_revision
    from tests.test_revision_quality_reevaluation import _accepted_project

    store = _accepted_project(tmp_path)
    state = store.load(1)
    state.transition_quality("inspecting")
    state.transition_quality("tolerated")
    store._save_next_version(state)

    receipt = reevaluate_accepted_revision(
        store, 1, evaluator=lambda *_: {
            "score": None, "passed": False, "generation_error": "rewrite_failed",
            "issues": ["重写生成失败，旧稿未获新采纳"],
        },
    )

    state = store.load(1)
    assert receipt["passed"] is False
    assert state.quality_status == "needs_review"
    assert state.score is None
    assert state.accepted_hash == receipt["content_hash"]

def test_unevaluated_only_does_not_trigger_blind_rewrite():
    from core.chapter_quality_gateway import ChapterQualityGateway

    generator = _Generator("不应生成")
    host = _ArcHost(_Inspector([90]), generator)
    gateway = ChapterQualityGateway(host, _plan(), chapter=1, outline_context={}, rewrite_budget=3)
    inspection = {
        "score": 90, "passed": False, "coverage": 0.92,
        "l0_violations": ["quality_evidence_unresolved"],
        "required_unevaluated_checks": ["setting_compliance"],
        "issues": ["必需检查未完成：setting_compliance；需补检或人工复核，不作为正文违规自动改写"],
        "warnings": ["setting_compliance 未完成评估：timeout"],
    }

    _res, content, _final, failure = gateway.rewrite_from_inspection(
        {"success": True, "content": "旧稿"}, "旧稿", inspection,
    )

    assert failure is None
    assert content == "旧稿"
    assert generator.calls == []

def test_skip_llm_required_checks_are_evidence_blocked():
    from core.quality_inspection_runtime import skip_llm_tasks

    inspection = {"issues": [], "suggestions": [], "not_evaluated": [], "l0_violations": []}
    tasks = {"character": (None,), "world": (None,), "word_count": (None,)}
    skip_llm_tasks(tasks, inspection)
    assert "character" in inspection["required_unevaluated_checks"]
    assert "world" in inspection["required_unevaluated_checks"]
    assert "quality_evidence_unresolved" in inspection["l0_violations"]
