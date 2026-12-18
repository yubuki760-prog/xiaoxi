"""质量处罚引文必须能在本次正文定位。"""

from __future__ import annotations

import json
from pathlib import Path

from core.quality_scoring_rules import BASE_DIMENSIONS, parse_scoring_result


def _all_dims(score=85):
    return {d["id"]: {"score": score, "deductions": [], "bonuses": []} for d in BASE_DIMENSIONS}


def _raw(dim_scores=None, **extra):
    payload = {
        "score": 85, "passed": True, "issues": [], "suggestions": [],
        "dimension_scores": dim_scores if dim_scores is not None else _all_dims(),
    }
    payload.update(extra)
    return json.dumps(payload, ensure_ascii=False)


def test_fabricated_redline_and_setting_quotes_do_not_penalize_real_chapter():
    from core.quality_scoring_rules import parse_scoring_result

    chapter = "沈砚秋蹲在维修站里，她按住录音机，听见真实的电流声。"
    raw = _raw(
        _all_dims(85),
        red_lines_violations=[{
            "rule_id": "pronoun_schizophrenia", "issue": "代词混用",
            "quote": "他问自己：这段秘密背后藏着未知威胁。", "penalty": -30,
        }],
        setting_compliance={
            "user_rejection_violations": [{
                "rejected_content": "代词混用", "quote": "他问自己", "penalty": -30,
            }],
            "writing_requirement_violations": [{
                "requirement": "禁止升华", "quote": "未知的威胁", "points": -15,
            }],
        },
    )
    result = parse_scoring_result(raw, chapter_content=chapter)
    assert result["score_audit"]["red_line_penalty"] == 0
    assert result["score_audit"]["setting_compliance_penalty"] == 0
    assert result["overall_score"] == 85
    assert len(result["unverified_findings"]) == 3
    assert all("未在本次正文定位" in item["reason"] for item in result["unverified_findings"])
    assert not any("代词混用" in issue for issue in result["issues"])
    assert result["evidence_conflict"] is True
    assert result["quality_status"] == "needs_review"
    assert result["passed"] is False


def test_unverified_findings_quarantine_model_rewrite_feedback():
    from core.quality_evidence_guard import apply_evidence_conflict

    result = {
        "issues": ["模型原始问题"],
        "suggestions": ["模型原始建议"],
        "modification_suggestions": ["删除老张的戏份"],
        "core_issues_summary": "虚构的结尾威胁",
        "dimension_scores": {"character_consistency": {
            "score": 70,
            "deductions": [{"reason": "虚构代词错乱", "quote": "他问自己"}],
            "comment": "主角代词崩坏",
        }},
        "reader_experience": {"reader_complaints": ["老张太工具人"]},
        "unverified_findings": [{"kind": "红线", "quote": "他问自己"}],
    }
    apply_evidence_conflict(result)
    assert result["evidence_conflict"] is True
    assert result["issues"] == []
    assert result["suggestions"] == []
    assert "modification_suggestions" not in result
    assert "core_issues_summary" not in result
    assert result["reader_experience"]["reader_complaints"] == []
    assert result["dimension_scores"]["character_consistency"]["deductions"] == []
    assert "comment" not in result["dimension_scores"]["character_consistency"]
    assert result["_raw_evidence_conflict_feedback"]["issues"] == ["模型原始问题"]


def test_semantic_violation_without_quote_is_not_treated_as_fabrication():
    raw = _raw(setting_compliance={"supplement_boundary_violations": [{
        "content": "补充了不存在的组织", "reason": "超出既定设定", "penalty": -10,
    }]})
    result = parse_scoring_result(raw, chapter_content="正文完全没有提供可摘录句子。")
    assert result["score_audit"]["setting_compliance_penalty"] == -10
    assert result["evidence_conflict"] is False


def test_real_redline_quote_still_penalized_with_chapter_evidence():
    chapter = "他按住录音机。她听见电流声。"
    raw = _raw(_all_dims(85), red_lines_violations=[{
        "rule_id": "pronoun_schizophrenia", "issue": "代词混用",
        "quote": "他按住录音机。她听见电流声。", "penalty": -30,
    }])
    result = parse_scoring_result(raw, chapter_content=chapter)
    assert result["score_audit"]["red_line_penalty"] == -30
    assert result["overall_score"] == 55


def test_render_prompt_binds_content_for_following_score_parse():
    from core.quality_evidence_guard import bind_chapter_content

    chapter = "她在维修站按住录音机，听见真实的电流声。"
    bind_chapter_content(chapter)
    raw = _raw(red_lines_violations=[{
        "rule_id": "pronoun_schizophrenia", "issue": "代词混用",
        "quote": "他问自己：未知威胁正在逼近。", "penalty": -30,
    }])
    result = parse_scoring_result(raw)
    assert result["score_audit"]["red_line_penalty"] == 0
    assert result["unverified_findings"][0]["kind"] == "红线"
    source = Path(__file__).parents[1] / "core/quality_scoring_rules.py"
    assert "bind_chapter_content(content)" in source.read_text(encoding="utf-8")


def test_invalid_response_does_not_leak_bound_chapter_into_next_parse():
    from core.quality_evidence_guard import bind_chapter_content

    bind_chapter_content("她在维修站按住录音机。")
    parse_scoring_result("not-json")
    result = parse_scoring_result(_raw(red_lines_violations=[{
        "rule_id": "pronoun_schizophrenia", "issue": "代词混用",
        "quote": "另一次独立解析中的他", "penalty": -30,
    }]))
    assert result["score_audit"]["red_line_penalty"] == -30
    assert result["unverified_findings"] == []
