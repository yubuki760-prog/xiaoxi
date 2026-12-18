"""自定义控制器反馈器不得丢弃统一篇幅与重复修正约束。"""
from __future__ import annotations

from types import SimpleNamespace

from core.chapter_quality_gateway import ChapterQualityGateway


def _gateway() -> ChapterQualityGateway:
    gateway = object.__new__(ChapterQualityGateway)
    gateway.chapter = 1
    gateway._feedback = lambda _inspection, _score: "控制器自定义反馈"
    return gateway


def _repetition_audit() -> dict:
    return {"hard_findings": [{
        "type": "within_chapter_shared_clause", "issue": "复用相同子句",
        "evidence": "空气仿佛凝固",
    }]}


def test_text_risk_audit_repetition_survives_custom_controller_feedback_builder():
    inspection = {
        "score": 62,
        "issues": ["第1章第14段与第11段复用36字相同子句，需改写"],
        "mechanical_issues": ["第1章第14段与第11段复用36字相同子句，需改写并提供新信息"],
        "text_risk_audit": _repetition_audit(),
    }

    guide = _gateway()._rewrite_guide(inspection, SimpleNamespace(score=62), False, "旧稿全文")

    assert "控制器自定义反馈" in guide["rewrite_feedback"]
    assert "【重复修正约束】" in guide["rewrite_feedback"]
    assert "续写模板" in guide["rewrite_feedback"]
    assert "【待修订原稿】" in guide["rewrite_feedback"]
    assert "旧稿全文" in guide["rewrite_feedback"]


def test_custom_builder_keeps_both_length_and_repetition_instructions():
    inspection = {
        "score": 62, "issues": [],
        "mechanical_issues": [
            "第1章篇幅：正文1645字，目标2000-3500字，硬范围1800-4000字；severe_short",
            "第1章第14段与第11段复用36字相同子句",
        ],
        "text_risk_audit": _repetition_audit(),
    }

    guide = _gateway()._rewrite_guide(inspection, SimpleNamespace(score=62), False, "旧稿")

    assert "至少补足155" in guide["rewrite_feedback"]
    assert "【重复修正约束】" in guide["rewrite_feedback"]
