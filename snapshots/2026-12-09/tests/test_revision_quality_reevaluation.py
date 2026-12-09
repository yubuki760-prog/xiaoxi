"""修订采纳后的新 hash 复评：通过、异常、低覆盖与离线边界。"""
from __future__ import annotations

from pathlib import Path

from core.chapter_state_store import ChapterStateStore
from core.prose_revision_service import RevisionService

TEXT = "林远有三张工牌。"
REPLACED = "林远手里有三张工牌。"


def _accepted_project(tmp_path: Path):
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, TEXT)
    running = store.start_run(1, expected_version=legacy.version, run_id="setup", fencing_token="setup", lease_seconds=600)
    original = store.write_candidate(1, expected_version=running.version, run_id="setup", fencing_token="setup", content=TEXT)
    store.commit_candidate(1, expected_version=original.version, run_id="setup", fencing_token="setup", content_hash=original.candidate_hash, quality_status="passed")
    return store


def _adopt(service: RevisionService, key: str):
    report = service.prepare(
        plan={"replacements": [{"start": 0, "end": len(TEXT), "replacement": REPLACED}]},
        protected_facts=["三张工牌"], idempotency_key=key,
    )
    return report, service.adopt(report)


def test_adopt_automatically_reevaluates_accepted_hash(tmp_path: Path):
    store = _accepted_project(tmp_path)

    def evaluator(content, chapter_num):
        assert content == REPLACED
        assert chapter_num == 1
        return {"score": 88, "passed": True, "quality_status": "passed", "issues": []}

    service = RevisionService(tmp_path, chapter_num=1, quality_evaluator=evaluator)
    report, result = _adopt(service, "reeval-1")
    state = store.load(1)
    assert result["quality_reevaluation"]["status"] == "passed"
    assert result["quality_reevaluation"]["score"] == 88
    assert state.accepted_hash == report["candidate_hash"]
    assert state.score == 88
    assert state.quality_status == "passed"
    assert state.disposition == "revision_reevaluation_passed"


def test_reevaluation_failure_keeps_needs_review_and_evidence(tmp_path: Path):
    store = _accepted_project(tmp_path)

    def broken(_content, _chapter):
        error = "model unavailable"
        raise RuntimeError(error)

    service = RevisionService(tmp_path, chapter_num=1, quality_evaluator=broken)
    _, result = _adopt(service, "reeval-fail")
    state = store.load(1)
    assert result["quality_reevaluation"]["status"] == "failed"
    assert "model unavailable" in result["quality_reevaluation"]["error"]
    assert state.quality_status == "needs_review"
    assert state.score is None


def test_low_coverage_is_needs_review_not_passed(tmp_path: Path):
    store = _accepted_project(tmp_path)
    service = RevisionService(
        tmp_path, chapter_num=1,
        quality_evaluator=lambda *_: {"score": 95, "passed": True, "coverage": 0.2, "score_basis": "partial"},
    )
    _, result = _adopt(service, "reeval-partial")
    state = store.load(1)
    assert result["quality_reevaluation"]["status"] == "needs_review"
    assert result["quality_reevaluation"]["passed"] is False
    assert result["quality_reevaluation"]["coverage"] == 0.2
    assert state.quality_status == "needs_review"


def test_reading_app_passes_model_call_into_revision_reevaluator(tmp_path, monkeypatch):
    from core.prose_reading_app import ReadingApplicationService

    captured = {}

    def fake_reevaluate(_store, _chapter, **kwargs):
        captured.update(kwargs)
        return {"status": "partial", "score": None, "content_hash": "hash"}

    monkeypatch.setattr(
        "core.revision_quality_reevaluation.reevaluate_accepted_revision",
        fake_reevaluate,
    )
    def model_call(*_args, **_kwargs):
        return {}

    service = ReadingApplicationService(
        tmp_path, chapter=1, model_call=model_call, rebuild_projections=False,
    )
    revision = service._revision_service()
    result = revision._reevaluate({"accepted_hash": "hash"})
    assert revision.model_call is model_call
    assert captured["model_call"] is model_call
    assert result["quality_reevaluation"]["status"] == "partial"


def test_receipt_hash_mismatch_is_rejected_and_reevaluated(tmp_path):
    import json

    store = _accepted_project(tmp_path)
    content_hash = store.load(1).accepted_hash
    service = RevisionService(
        tmp_path, chapter_num=1, quality_evaluator=lambda *_: {
            "score": 88, "passed": True, "coverage": 1.0,
        },
    )
    receipt_dir = store.chapter_system_dir(1) / "quality_receipts"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    (receipt_dir / f"{content_hash}.json").write_text(json.dumps({
        "content_hash": "old-hash", "status": "passed", "score": 100,
    }), encoding="utf-8")
    result = service._attach_current_receipt({"accepted_hash": content_hash})
    assert result["quality_reevaluation"]["content_hash"] == content_hash
    assert result["quality_reevaluation"]["score"] == 88


def test_default_evaluator_passes_project_context_and_local_model(monkeypatch, tmp_path):
    import core.revision_quality_reevaluation as module

    captured = {}

    class _Inspector:
        def __init__(self, **kwargs):
            captured["init"] = kwargs

        def inspect_chapter(self, **kwargs):
            captured["inspect"] = kwargs
            return {"score": 80, "passed": True}

    monkeypatch.setattr("core.quality_inspector.QualityInspector", _Inspector)
    monkeypatch.setattr(module, "load_quality_rules", dict)

    def model_call(*_args, **_kwargs):
        return {}

    module.default_chapter_evaluator("正文", 3, tmp_path, model_call=model_call)
    task_plan = captured["inspect"]["task_plan"]
    assert task_plan["project_dir"] == str(tmp_path)
    assert task_plan["skip_llm_checks"] is False
    assert captured["init"]["model_client"] is model_call


def test_default_evaluator_marks_llm_dimensions_not_evaluated(tmp_path: Path, monkeypatch):
    import core.config as config
    from core.revision_quality_reevaluation import default_chapter_evaluator

    def forbidden_global_call(*_args, **_kwargs):
        error = "复评不得隐式读取全局云端 Provider"
        raise AssertionError(error)

    monkeypatch.setattr(config, "call_ollama_safe", forbidden_global_call)
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai_compat")
    result = default_chapter_evaluator("林远走进西门，把三张工牌交给王队。", 1, tmp_path)
    assert any(item["check"] == "comprehensive" for item in result["not_evaluated"])
    assert result["scores"] == {} or all(
        isinstance(value, (int, float)) for value in result["scores"].values()
    )
