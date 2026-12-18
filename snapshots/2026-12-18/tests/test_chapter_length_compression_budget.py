"""超长修订必须同时给出字数预算、章纲必保留结果与禁止扩展边界。"""
from __future__ import annotations

from core.chapter_length_rewrite_guidance import length_rewrite_instruction
from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback


def _inspection(status="severe_long", current=5256):
    return {
        "chapter": 3,
        "text_audit": {"length": {
            "status": status, "non_whitespace_chars": current,
            "target_range": [2400, 4200], "hard_range": [2160, 4800],
        }},
        "chapter_outline": {
            "summary": "纠正旧案定性并正式入档",
            "key_scenes": ["当面对质并承认旧案结论错误", "完成正式入档"],
        },
    }


def test_severe_long_instruction_contains_joint_budget_and_required_results():
    text = length_rewrite_instruction(_inspection())

    assert "5256" in text and "4800" in text and "456" in text
    assert "当面对质并承认旧案结论错误" in text
    assert "完成正式入档" in text
    assert "不得新增" in text and "下一章" in text
    assert "不得删除" in text or "不得省略" in text


def test_above_target_uses_target_ceiling_and_does_not_invent_scenes():
    text = length_rewrite_instruction(_inspection("above_target", 4359))

    assert "4200" in text and "159" in text
    assert "纠正旧案定性并正式入档" in text
    assert "下一章" in text


def test_short_expansion_does_not_gain_compression_budget():
    inspection = _inspection("severe_short", 1100)
    text = length_rewrite_instruction(inspection)

    assert "至少补足" in text
    assert "须压缩到" not in text


def test_real_rewrite_feedback_contains_joint_compression_contract():
    inspection = _inspection()

    feedback = compose_rewrite_feedback("只处理质量问题", inspection, "旧稿")

    assert "须至少删减456字" in feedback
    assert "当面对质并承认旧案结论错误" in feedback
    assert "禁止新增下一章调查线" in feedback
    assert "【待修订原稿】" in feedback
