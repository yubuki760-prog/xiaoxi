"""虚构 L0 证据与冲突响应不得驱动否决或盲重写。"""

from __future__ import annotations

from core.quality_scoring_rules import parse_scoring_result
from tests.test_quality_evidence_guard import _raw


def test_fabricated_l0_quote_cannot_veto_chapter():
    raw = _raw(
        l0_violations=[
            {
                "rule_id": "l0_continuity_hard_error",
                "issue": "虚构的连续性硬错误",
                "quote": "老张在结尾开枪",
            }
        ]
    )
    result = parse_scoring_result(raw, chapter_content="她独自在维修站听雨声，没有老张。")
    assert result["l0_violations"] == []
    assert result["evidence_conflict"] is True
    assert result["passed"] is False
    assert result["quality_status"] == "needs_review"


def test_evidence_conflict_does_not_trigger_blind_rewrite():
    from core.chapter_quality_gateway import ChapterQualityGateway, evaluate_chapter_quality

    class Generator:
        def __init__(self):
            self.calls = 0

        def generate_chapter(self, **kwargs):
            self.calls += 1
            return {"success": True, "content": "不应生成的另一稿"}

    class Controller:
        def __init__(self):
            self.chapter_generator = Generator()

    controller = Controller()
    gateway = ChapterQualityGateway(controller, {"task_id": "t"}, chapter=1, rewrite_budget=3)
    gateway._outline_loaded = True
    inspection = {
        "passed": False,
        "score": 76,
        "overall_score": 76,
        "coverage": 0.9,
        "dimension_scores": {"character_consistency": {"score": 76}},
        "quality_status": "needs_review",
        "evidence_conflict": True,
        "l0_violations": [],
        "issues": [],
        "suggestions": [],
    }
    generation = {"success": True, "content": "现有候选正文"}
    decision = evaluate_chapter_quality(inspection, generation, chapter=1)
    assert decision.passed is False
    result, _, _, error = gateway.rewrite_from_inspection(
        generation,
        "现有候选正文",
        inspection,
    )
    assert error is None
    assert controller.chapter_generator.calls == 0
    assert result is generation


def test_evidence_conflict_with_other_real_issues_still_rewrites_once():
    from core.chapter_quality_gateway import ChapterQualityGateway

    class Generator:
        def __init__(self):
            self.calls = []

        def generate_chapter(self, **kwargs):
            self.calls.append(kwargs)
            return {"success": False, "error": "stop-after-one-test-rewrite"}

    class Controller:
        def __init__(self):
            self.chapter_generator = Generator()

    controller = Controller()
    gateway = ChapterQualityGateway(controller, {"task_id": "t"}, chapter=1, rewrite_budget=1)
    gateway._outline_loaded = True
    inspection = {
        "passed": False,
        "score": 65,
        "overall_score": 65,
        "coverage": 0.54,
        "dimension_scores": {"character_consistency": {"score": 65}},
        "quality_status": "needs_review",
        "evidence_conflict": True,
        "l0_violations": ["quality_evidence_unresolved"],
        "issues": [
            "禁令指控缺少可定位原文或引文失实；不得作为已确认违规自动改写，保留候选待复核",
            "无项目指导包，无法验证指导包约束（数据缺失，不否决）",
            "情感转折突兀，需要补充心理缓冲",
        ],
        "suggestions": [],
    }
    generation = {"success": True, "content": "现有候选正文"}
    _, _, _, error = gateway.rewrite_from_inspection(generation, "现有候选正文", inspection)
    assert error is not None
    assert len(controller.chapter_generator.calls) == 1
    guide = controller.chapter_generator.calls[0]["continuation_guide"]
    feedback = guide["rewrite_feedback"]
    assert "情感转折突兀" in feedback
    assert "不得作为已确认违规自动改写" not in feedback
    assert "无项目指导包" not in feedback
    assert "quality_evidence_unresolved" not in feedback
