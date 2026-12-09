"""重写反馈与候选选择的高影响回归。"""
from types import SimpleNamespace

from core.quality_feedback_builder import build_targeted_feedback


def test_detailed_style_suggestions_do_not_hide_substantive_issues():
    inspection = {
        "revision_suggestions": [{
            "target": "REPETITION", "position": "第2段",
            "snippet": "他握紧拳头", "suggestion": "替换重复动作",
        }],
        "issues": [
            {"type": "character_identity", "issue": "林照耳翻到林照耳的号码",
             "suggestion": "核对拨号对象，避免角色联系自己"},
            "第7段地点从档案馆无过渡跳回便利店",
        ],
        "l0_violations": ["l0_character_consistency"],
    }
    text = build_targeted_feedback(inspection, 55)
    assert "替换重复动作" in text
    assert "林照耳翻到林照耳的号码" in text
    assert "地点从档案馆" in text
    assert "l0_character_consistency" in text


def test_dict_issues_do_not_crash_feedback_deduplication():
    text = build_targeted_feedback({
        "issues": [{"issue": "人物身份冲突", "suggestion": "修正拨号对象"}],
    }, 40)
    assert "人物身份冲突" in text and "修正拨号对象" in text


def test_low_coverage_high_score_does_not_beat_more_complete_candidate():
    from core.chapter_quality_gateway import ChapterQualityGateway, QualityDecision

    selector = ChapterQualityGateway._better_retry_candidate
    high_partial = QualityDecision(
        score=95, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="partial", coverage=0.2,
    )
    reviewed = QualityDecision(
        score=72, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="needs_review", coverage=0.9,
    )
    assert selector(reviewed, high_partial) is True
    assert selector(high_partial, reviewed) is False


def test_same_coverage_prefers_fewer_unverified_items_then_score():
    from core.chapter_quality_gateway import ChapterQualityGateway, QualityDecision

    selector = ChapterQualityGateway._better_retry_candidate
    complete = QualityDecision(
        score=70, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="needs_review", coverage=0.9, unverified=[],
    )
    missing = QualityDecision(
        score=90, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="partial", coverage=0.9,
        unverified=[{"check": "character"}],
    )
    assert selector(complete, missing) is True


def test_missing_character_roster_does_not_outweigh_better_retry_score():
    from core.chapter_quality_gateway import ChapterQualityGateway, QualityDecision

    selector = ChapterQualityGateway._better_retry_candidate
    initial = QualityDecision(
        score=45, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="needs_review",
    )
    retry = QualityDecision(
        score=55, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="needs_review",
        unverified=[{
            "check": "identity_continuity",
            "reason": "缺少角色名单，未执行身份自指模式检查",
        }],
    )
    assert selector(retry, initial) is True
    assert selector(initial, retry) is False

    check_failed = QualityDecision(
        score=90, disposition=SimpleNamespace(value="retried"), passed=False,
        quality_status="partial",
        unverified=[{"check": "identity_continuity", "reason": "检查执行异常"}],
    )
    assert selector(initial, check_failed) is True
