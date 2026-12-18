"""重写批语只含可执行问题；证据未闭合时不得盲重写。"""
from __future__ import annotations


def _inspection(score=82):
    return {
        "score": score, "overall_score": score, "passed": False,
        "coverage": 1.0, "score_basis": "evaluated",
        "issues": [], "suggestions": [], "mechanical_issues": [],
    }


def test_non_actionable_coverage_noise_is_removed_from_actual_rewrite_prompt():
    from core.quality_feedback_builder import build_targeted_feedback

    inspection = _inspection()
    inspection["issues"] = [
        "章首钩子偏弱，需要让异常事件更早发生",
        "quality_evidence_unresolved",
        "必需检查未完成：character；lore_revelation",
        "[ai_translation_and_broadcast_tone] 未评估：评分缺失",
        "无项目指导包：无法验证用户要求（数据缺失，不否决）",
    ]
    feedback = build_targeted_feedback(inspection, 82)
    assert "章首钩子偏弱" in feedback
    assert "quality_evidence_unresolved" not in feedback
    assert "未评估" not in feedback
    assert "无项目指导包" not in feedback
    assert "必须重排或重写对应场景" in feedback


def test_cross_chapter_approximate_repetition_does_not_attach_full_old_draft():
    from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback

    inspection = _inspection()
    inspection["text_risk_audit"] = {"hard_findings": [{
        "type": "approximate_repetition", "source_chapter": 2,
        "evidence": "门外的声音再次响起",
    }]}
    feedback = compose_rewrite_feedback("删除跨章复述并写新进展", inspection, "旧稿全文" * 100)
    assert "不附旧稿全文" in feedback
    assert "----- 原稿开始 -----" not in feedback
    assert ("旧稿全文" * 10) not in feedback


def test_unverified_lore_alone_stops_before_blind_rewrite(monkeypatch):
    from core.chapter_quality_gateway import ChapterQualityGateway

    monkeypatch.setattr("core.ai_controller_helpers.opening_rewrite_budget", lambda *_: 5)
    notice = "揭露节奏指控缺少正文引文或权威未来计划，保留待复核"
    inspection = {
        **_inspection(95), "claims_unverified": True, "evidence_conflict": False,
        "issues": [notice], "l0_violations": ["quality_evidence_unresolved"],
    }

    class _Generator:
        def __init__(self):
            self.calls = []

        def generate_chapter(self, **kwargs):
            self.calls.append(kwargs)
            return {"success": True, "content": "不应生成的新稿"}

    class _Controller:
        def __init__(self):
            self.chapter_generator = _Generator()
            self.quality_inspector = None

        def _log(self, message, level="INFO"):
            pass

    controller = _Controller()
    gateway = ChapterQualityGateway(
        controller, {"task_id": "t", "project_dir": "", "quality_rules": {}},
        chapter=1, outline_context={},
    )
    _, content, final_inspection, failure = gateway.rewrite_from_inspection(
        {"success": True, "content": "原正文"}, "原正文", inspection,
    )
    assert failure is None
    assert controller.chapter_generator.calls == []
    assert content == "原正文"
    assert final_inspection["claims_unverified"] is True
