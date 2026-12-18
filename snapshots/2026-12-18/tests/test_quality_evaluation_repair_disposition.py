"""评分覆盖不完整时先补评；完整评分的真实正文问题仍进入修订。"""
from __future__ import annotations


def test_incomplete_evaluation_requests_assessment_repair_not_prose_rewrite():
    from core.quality_decision_evidence import rewrite_disposition

    inspection = {
        "coverage": 0.66,
        "unverified": [{"dimension": "worldbuilding_and_lore", "reason": "评分缺失或类型非法"}],
        "dimension_scores": {
            "worldbuilding_and_lore": {"score": None, "status": "not_evaluated"},
        },
        "issues": ["设定一致性需加强"],
        "l0_violations": [],
    }
    decision = rewrite_disposition(inspection, coverage=0.66, low_coverage=True)
    assert decision["action"] == "repair_evaluation"
    assert decision["rewrite_prose"] is False
    assert "worldbuilding_and_lore" in decision["missing_dimensions"]


def test_real_low_score_with_complete_coverage_still_rewrites_prose():
    from core.quality_decision_evidence import rewrite_disposition

    inspection = {"coverage": 1.0, "unverified": [], "issues": ["战斗缺乏因果"], "l0_violations": []}
    decision = rewrite_disposition(inspection, coverage=1.0, low_coverage=False)
    assert decision["action"] == "rewrite_prose"
    assert decision["rewrite_prose"] is True


def test_evaluated_dimension_deduction_survives_incomplete_coverage():
    from core.quality_decision_evidence import rewrite_disposition

    inspection = {
        "coverage": 0.66,
        "unverified": [{"dimension": "worldbuilding_and_lore"}],
        "dimension_scores": {
            "worldbuilding_and_lore": {"score": None, "status": "not_evaluated"},
            "plot_pacing_and_structure": {
                "score": 55,
                "deductions": [{"reason": "章尾没有形成新的结果", "quote": "他离开房间"}],
            },
        },
        "issues": [],
        "l0_violations": [],
    }
    decision = rewrite_disposition(inspection, coverage=0.66, low_coverage=True)
    assert decision["action"] == "rewrite_prose"
    assert decision["rewrite_prose"] is True


def test_gateway_stops_before_rewrite_and_preserves_content_hash():
    from core.chapter_quality_gateway import ChapterQualityGateway
    from core.chapter_quality_gateway_rewrite import has_unclosed_evidence

    class Generator:
        calls = 0

        def generate_chapter(self, **_kwargs):
            self.calls += 1
            message = "评估未完成时不得调用正文重写"
            raise AssertionError(message)

    class Controller:
        chapter_generator = Generator()

        def _log(self, *_args, **_kwargs):
            pass

    gateway = ChapterQualityGateway(Controller(), {"task_id": "t1"}, chapter=1)
    inspection = {
        "coverage": 0.66,
        "unverified": [{"dimension": "worldbuilding_and_lore"}],
        "dimension_scores": {
            "worldbuilding_and_lore": {"score": None, "status": "not_evaluated"},
        },
        "issues": ["设定一致性需加强"],
        "l0_violations": [],
    }
    content = "正文不得改变"
    original_hash = gateway._content_hash(content)

    assert has_unclosed_evidence(gateway, inspection) is True
    assert inspection["evaluation_repair_required"] is True
    assert inspection["rewrite_stopped_reason"] == "evaluation_incomplete"
    assert gateway._content_hash(content) == original_hash
    assert gateway.generator.calls == 0


def _missing_required_inspection():
    return {
        "coverage": 0.66,
        "unverified": [{"dimension": "worldbuilding_and_lore"}],
        "dimension_scores": {
            "worldbuilding_and_lore": {"score": None, "status": "not_evaluated"},
        },
        "issues": [],
        "l0_violations": [],
        "checks": {"outline_required_results": {
            "passed": False,
            "missing_results": [{"result": "完成正式入档", "outline_basis": "销毁前正式入档"}],
            "unverified_results": [],
            "suggestion": "补写实际归档结果，不要停留在等待复核。",
        }},
    }


def test_confirmed_required_result_missing_stays_actionable_when_already_retried():
    from core.quality_decision_required_results import apply_required_results_disposition
    from core.quality_fallback import QualityAction

    inspection = _missing_required_inspection()
    disposition, issues, _ = apply_required_results_disposition(
        inspection, QualityAction.RETRIED, ["评分覆盖不足"], [],
    )

    assert disposition == QualityAction.RETRIED
    assert any("章纲关键结果未完成" in item and "正式入档" in item for item in issues)
    assert any("补写实际归档结果" in item and "修订要求" in item for item in issues)


def test_required_result_missing_not_diverted_to_evaluation_repair():
    from core.chapter_quality_gateway import evaluate_chapter_quality
    from core.quality_decision_evidence import rewrite_disposition

    inspection = {**_missing_required_inspection(), "score": 75, "passed": True}
    decision = evaluate_chapter_quality(inspection, {}, chapter=3, task_plan={})
    rewrite = rewrite_disposition(inspection, coverage=0.66, low_coverage=True)
    evaluate_chapter_quality(inspection, {}, chapter=3, task_plan={})

    assert decision.passed is False
    assert rewrite["action"] == "rewrite_prose"
    assert rewrite["rewrite_prose"] is True
    raw_mechanical = inspection.get("mechanical_issues")
    assert isinstance(raw_mechanical, list)
    messages = [x for x in raw_mechanical if "章纲关键结果未完成" in x]
    assert len(messages) == 1


def test_rewrite_disposition_policy_module_direct_behavior_and_reexport():
    """R1：拆分模块 core/quality_rewrite_disposition.py 自身可断言，且与旧入口同对象。"""
    from core.quality_decision_evidence import rewrite_disposition as reexported
    from core.quality_rewrite_disposition import rewrite_disposition as policy_direct

    assert policy_direct is reexported
    decision = policy_direct(
        {
            "dimension_scores": {"worldbuilding_and_lore": {"score": None, "status": "not_evaluated"}},
            "issues": [],
            "l0_violations": [],
        },
        coverage=0.66,
        low_coverage=True,
    )
    assert decision["action"] == "repair_evaluation"
    assert decision["rewrite_prose"] is False
