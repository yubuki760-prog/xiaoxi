"""重写候选选择：覆盖率、未核验项、角色名单与重试分数。"""
from __future__ import annotations

from core.quality_fallback import QualityAction


def test_low_coverage_high_score_does_not_beat_more_complete_candidate():
    from core.chapter_quality_gateway import ChapterQualityGateway, QualityDecision

    selector = ChapterQualityGateway._better_retry_candidate
    high_partial = QualityDecision(
        score=95, disposition=QualityAction.RETRIED, passed=False,
        quality_status="partial", coverage=0.2,
    )
    reviewed = QualityDecision(
        score=72, disposition=QualityAction.RETRIED, passed=False,
        quality_status="needs_review", coverage=0.9,
    )
    assert selector(reviewed, high_partial) is True
    assert selector(high_partial, reviewed) is False


def test_same_coverage_prefers_fewer_unverified_items_then_score():
    from core.chapter_quality_gateway import ChapterQualityGateway, QualityDecision

    selector = ChapterQualityGateway._better_retry_candidate
    complete = QualityDecision(
        score=70, disposition=QualityAction.RETRIED, passed=False,
        quality_status="needs_review", coverage=0.9, unverified=[],
    )
    missing = QualityDecision(
        score=90, disposition=QualityAction.RETRIED, passed=False,
        quality_status="partial", coverage=0.9,
        unverified=[{"check": "character"}],
    )
    assert selector(complete, missing) is True


def test_missing_character_roster_does_not_outweigh_better_retry_score():
    from core.chapter_quality_gateway import ChapterQualityGateway, QualityDecision

    selector = ChapterQualityGateway._better_retry_candidate
    initial = QualityDecision(
        score=45, disposition=QualityAction.RETRIED, passed=False,
        quality_status="needs_review",
    )
    retry = QualityDecision(
        score=55, disposition=QualityAction.RETRIED, passed=False,
        quality_status="needs_review",
        unverified=[{
            "check": "identity_continuity",
            "reason": "缺少角色名单，未执行身份自指模式检查",
        }],
    )
    assert selector(retry, initial) is True

    check_failed = QualityDecision(
        score=90, disposition=QualityAction.RETRIED, passed=False,
        quality_status="partial",
        unverified=[{"check": "identity_continuity", "reason": "检查执行异常"}],
    )
    assert selector(initial, check_failed) is True
