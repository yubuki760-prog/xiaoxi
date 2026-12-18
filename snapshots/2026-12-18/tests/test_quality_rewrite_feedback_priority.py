"""重写反馈优先级、篇幅与重复约束回归。"""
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


def test_severe_short_feedback_requires_real_scene_expansion_not_padding():
    inspection = {
        "issues": ["综合参与度偏低"],
        "mechanical_issues": [
            "第1章篇幅：正文1645字，目标2000-3500字，硬范围1800-4000字；severe_short",
        ],
        "text_audit": {"length": {
            "status": "severe_short", "non_whitespace_chars": 1645,
            "target_range": [2000, 3500], "hard_range": [1800, 4000],
        }},
    }
    text = build_targeted_feedback(inspection, 72)
    assert "优先处理篇幅硬伤" in text
    assert "至少补足155" in text
    assert "1800" in text
    assert "展开" in text
    assert "不得重复前文" in text or "不得注水" in text
    assert text.index("篇幅") < text.index("参与度")


def test_length_instruction_works_from_mechanical_issue_without_text_audit():
    text = build_targeted_feedback({
        "issues": [],
        "mechanical_issues": [
            "第1章篇幅：正文1645字，目标2000-3500字，硬范围1800-4000字；severe_short",
        ],
    }, 72)
    assert "优先处理篇幅硬伤" in text
    assert "至少补足155" in text


def test_repetition_feedback_has_locations_and_keeps_revision_draft():
    from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback

    inspection = {"text_risk_audit": {"hard_findings": [{
        "type": "within_chapter_shared_clause", "paragraph_index": 17,
        "first_paragraph_index": 10, "shared_chars": 68,
        "evidence": "培养皿突然爆发蓝光，那股力量冲击视网膜。",
        "previous_evidence": "培养皿突然爆发蓝光，那股力量冲击视网膜。",
    }]}}
    draft = "沈砚秋站在实验台边。"
    text = compose_rewrite_feedback("基础反馈", inspection, draft)
    assert "paragraph_index=17" in text
    assert "共享68字" in text
    assert "培养皿突然爆发蓝光" in text
    assert "【待修订原稿】" in text
    assert draft in text


def test_dict_issues_do_not_crash_feedback_deduplication():
    text = build_targeted_feedback({
        "issues": [{"issue": "人物身份冲突", "suggestion": "修正拨号对象"}],
    }, 40)
    assert "人物身份冲突" in text
    assert "修正拨号对象" in text
