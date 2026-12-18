"""章节验收出口必须携带真实 envelope；缺失分不得变成误导性 0 分。"""
from types import SimpleNamespace

from core.book_run_adapter import ActiveChainBookAdapter as BookRunAdapter
from core.chapter_quality_gateway import QualityDecision, evaluate_chapter_quality


def _decision(**overrides):
    values = dict(
        score=None, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="unverified", l0_violations=[], mechanical_issues=[],
    )
    values.update(overrides)
    return QualityDecision(**values)


def test_all_missing_gateway_score_is_none_and_carries_unverified():
    inspection = {"score": None, "passed": False, "coverage": 0.0,
                  "score_basis": "unverified", "unverified": [{"dimension": "plot"}]}
    decision = evaluate_chapter_quality(inspection, {"content": "正文"}, task_plan={})
    assert decision.score is None
    assert decision.passed is False
    assert decision.coverage == 0.0
    assert decision.unverified == [{"dimension": "plot"}]
    assert "coverage" in decision.as_dict()


def _adapter():
    adapter = object.__new__(BookRunAdapter)
    adapter._preserve_failed_candidate = lambda *_args, **_kwargs: None
    return adapter


def test_helper_generate_inspect_row_carries_unverified_envelope(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from core.ai_controller_helpers import AIControllerHelperMixin
    from core.chapter_application_service import ChapterApplicationService

    class Generator:
        def generate_chapter(self, **_kwargs):
            return {"success": True, "content": "正文", "summary": "摘要"}

    class Inspector:
        def inspect_chapter(self, **_kwargs):
            return {"score": None, "passed": False, "coverage": 0.0,
                    "score_basis": "unverified", "unverified": [{"dimension": "plot"}]}

    host = SimpleNamespace(
        chapter_generator=Generator(), quality_inspector=Inspector(),
        progress_tracker=SimpleNamespace(update_progress=lambda **_kw: True),
        error_handler=SimpleNamespace(record_error=lambda **_kw: "err"),
        event_bus=SimpleNamespace(publish=lambda *_a, **_kw: None),
        _log=lambda *_a, **_kw: None,
    )
    monkeypatch.setattr(ChapterApplicationService, "persist_quality_audit", lambda *_a: None)
    monkeypatch.setattr(ChapterApplicationService, "commit", None, raising=False)
    raw = AIControllerHelperMixin._gcb_generate_and_inspect(
        host, "task", 1, {
            "task_id": "task", "project_dir": str(tmp_path),
            "characters": [{"name": "主角"}],
        },
    )
    row = raw["result"]
    assert row["final_score"] is None
    assert row["coverage"] == 0.0
    assert row["unverified"] == [{"dimension": "plot"}]
    assert row["quality_passed"] is False
    assert row["literary_quality_verified"] is False


def test_batch_macro_without_scores_is_unverified_not_100(tmp_path):
    from core.ai_controller_helpers import AIControllerHelperMixin

    class Macro(AIControllerHelperMixin):
        def _log(self, *_args, **_kwargs):
            pass

    score, feedback = Macro()._gcb_macro_acceptance(
        [{"success": True, "final_score": None}], 1, 0, 1,
    )
    assert score is None
    assert "未形成" in feedback and "100" not in feedback


def test_formal_payload_preserves_envelope_and_human_review_boundary():
    adapter = _adapter()
    inspection = {
        "coverage": 0.3, "score_basis": "partial",
        "unverified": [{"dimension": "prose"}],
        "dimension_scores": {"plot": {"score": 80}},
        "score_audit": {"formula": "weighted"},
    }
    decision = _decision(score=82, quality_status="partial")
    outcome = {
        "content": "正文", "inspection": inspection, "generation_res": {},
        "decision": decision, "attempts": [],
    }
    payload = adapter._formal_payload(1, outcome)
    assert payload["score"] == 82
    assert payload["coverage"] == 0.3
    assert payload["unverified"] == inspection["unverified"]
    assert payload["dimension_scores"] == inspection["dimension_scores"]
    assert payload["quality_envelope"]["score_audit"] == {"formula": "weighted"}
    assert payload["literary_quality_verified"] is False
    assert payload["human_review_status"] == "pending"


def test_legacy_batch_macro_without_scores_is_unverified_not_100():
    from core.ai_controller_helpers import AIControllerHelperMixin

    score, feedback = AIControllerHelperMixin._bf_macro_score([
        {"success": True},
        {"success": True, "final_score": None},
        {"success": True, "final_score": float("nan")},
    ])
    assert score is None
    assert "未形成" in feedback and "100" not in feedback


def test_batch_macro_ignores_bool_and_uses_explicit_quality_score():
    from core.batch_quality_summary import macro_score

    assert macro_score([
        {"success": True, "final_score": True},
        {"success": True, "quality_score": 80},
        {"success": False, "final_score": 100},
    ]) == 80.0


def test_unknown_coverage_is_none_not_negative_one():
    decision = _decision()
    assert decision.coverage is None
    assert decision.as_dict()["coverage"] is None


def test_formal_payload_preserves_existing_human_review_status():
    adapter = _adapter()
    outcome = {
        "content": "正文", "inspection": {}, "generation_res": {}, "decision": _decision(),
        "human_review_status": "approved",
    }
    payload = adapter._formal_payload(1, outcome)
    assert payload["human_review_status"] == "approved"


def test_formal_payload_exempt_low_coverage_is_still_not_literary_verified():
    adapter = _adapter()
    inspection = {"coverage": 0.2, "score_basis": "partial", "unverified": ["all"]}
    decision = _decision(score=90, passed=True, quality_status="exempt",
                         disposition=SimpleNamespace(value="exempt"))
    payload = adapter._formal_payload(1, {
        "content": "正文", "inspection": inspection, "generation_res": {},
        "decision": decision,
    })
    assert payload["accepted"] is True
    assert payload["coverage"] == 0.2
    assert payload["literary_quality_verified"] is False
    assert payload["human_review_status"] == "pending"
