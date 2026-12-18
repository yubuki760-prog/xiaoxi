"""揭露节奏：权威边界、正文引文、未验证阻断与真实计划读取。"""
from __future__ import annotations

from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


class _Host(QualityAIConsistencyMixin):
    quality_pass_threshold = 60


def test_unplanned_premature_revelation_cannot_force_score_40():
    result = _Host()._lore_result(
        {"is_compliant": False, "score": 75, "issues": ["模型臆称第二章计划揭露"],
         "premature_revelations": ["算法熵增税已触发"]},
        planned_future_revelations=[],
    )
    assert result["score"] == 75
    assert result["passed"] is False
    assert result["claims_unverified"] is True
    assert result["premature_revelations_unverified"] == ["算法熵增税已触发"]


def test_unplanned_premature_claim_without_quote_is_review_not_fact():
    result = _Host()._lore_result(
        {"is_compliant": True, "score": 95, "issues": ["第二章计划揭露"],
         "premature_revelations": ["算法熵增税的名称与触发机制"]},
        planned_future_revelations=[],
        content="沈砚秋在雨夜修复义肢，系统警报响起。",
        reveal_boundaries=[],
    )
    assert result["score"] == 95
    assert result["passed"] is False
    assert result["claims_unverified"] is True
    assert result["confirmed_premature_revelations"] == []
    assert result["requires_review"] is True


def test_boundary_and_exact_quote_confirm_premature_revelation():
    content = "广播响起：算法熵增税的完整阈值与扣除机制已对她公开。"
    result = _Host()._lore_result(
        {"is_compliant": True, "score": 95, "issues": [],
         "premature_revelations": [{
             "content": "第一章完全揭露算法熵增税的阈值和扣除机制",
             "quote": "算法熵增税的完整阈值与扣除机制",
         }]},
        planned_future_revelations=[],
        content=content,
        reveal_boundaries=["算法熵增税的具体运作机制和阈值不得在第一章完全揭露，需逐步拼凑。"],
    )
    assert result["score"] == 40
    assert result["passed"] is False
    assert len(result["confirmed_premature_revelations"]) == 1


def test_name_and_broadcast_alone_do_not_prove_full_mechanism_reveal():
    from core.lore_revelation_evidence import boundary_supports_claim

    boundary = ["算法熵增税的具体运作机制和阈值不得在第一章过早完全揭露，需逐步拼凑。"]
    claim = "广播提到算法熵增税已触发"
    assert boundary_supports_claim(claim, boundary) == []


def test_unverified_lore_claim_reaches_actionable_rewrite_feedback():
    from core.lore_revelation_evidence import apply_lore_evidence_to_inspection
    from core.quality_rewrite_feedback_policy import has_actionable_feedback

    inspection = {}
    apply_lore_evidence_to_inspection({"lore_revelation": {
        "claims_unverified": True,
        "premature_revelation_evidence": [{
            "status": "unverified", "chapter": 3,
            "claim": "提前解释记忆代价的完整机制",
            "quote": "显影液会透支记忆与理智，停止使用就会精神崩溃",
            "reason": "no_authoritative_future_boundary",
        }],
    }}, inspection)
    assert has_actionable_feedback(inspection) is True
    from core.quality_feedback_builder import issue_parts

    feedback = "\n".join(issue_parts(inspection))
    assert "记忆代价" in feedback
    assert "显影液会透支记忆" in feedback


def test_source_boundary_does_not_confirm_cost_mechanism_revelation():
    from core.lore_revelation_evidence import boundary_supports_claim

    boundaries = [
        "静默显影液的具体合成来源及制造者必须在故事中段作为伏笔回收或作为禁忌提及。",
        "核心案件的幕后黑手身份不得在前三章完全揭露。",
    ]
    claim = "静默显影液的具体代价机制：透支使用者的记忆与理智，停止使用会精神崩溃"
    assert boundary_supports_claim(claim, boundaries) == []
    source_claim = "第三章直接揭露静默显影液的具体合成来源与制造者身份"
    assert boundary_supports_claim(source_claim, boundaries) == [boundaries[0]]


def test_real_name_only_quote_does_not_prove_complete_mechanism_reveal():
    content = "“算法熵增税……\"沈砚秋低声念着这个被她忽略已久的隐形规则。"
    claim = {
        "content": "完整揭露算法熵增税的具体运作机制、阈值及背景",
        "quote": "\"‘算法熵增税……\"沈砚秋低声念着这个被她忽略已久的隐形规则。",
    }
    result = _Host()._lore_result(
        {"is_compliant": False, "score": 65, "issues": ["违反边界"],
         "premature_revelations": [claim]},
        planned_future_revelations=[], content=content,
        reveal_boundaries=["算法熵增税的具体运作机制和阈值不得在第一章完全揭露。"],
    )
    assert result["confirmed_premature_revelations"] == []
    assert result["premature_revelations_unverified"] == []
    assert len(result["unsupported_premature_claims"]) == 1
    assert result["premature_revelation_evidence"][0]["has_quote"] is True
    assert result["premature_revelation_evidence"][0]["quote_supports_claimed_aspect"] is False


def test_planned_future_revelation_still_forces_failure():
    result = _Host()._lore_result(
        {"is_compliant": True, "score": 90, "issues": [],
         "premature_revelations": ["算法熵增税"]},
        planned_future_revelations=[{"chapter_num": 2, "content": "算法熵增税"}],
    )
    assert result["score"] == 40
    assert result["passed"] is False


def test_current_scene_police_action_is_not_a_future_world_truth_revelation():
    from core.lore_revelation_evidence import evidence_status

    content = (
        "左眼闪着红光的男人举起电磁脉冲枪。“根据修正案，你已被定性为认知病毒传播源头。”\n"
        "电流杂音从雨声中传来，那是黑帮利用城市电网制造混乱的信号。"
    )
    claimed = [
        {
            "content": "城市安全局特别行动科代号猎犬及非法持有试剂被定性为认知病毒传播源头",
            "quote": "左眼闪着红光的男人举起电磁脉冲枪。根据修正案，你已被定性为认知病毒传播源头。",
        },
        {
            "content": "黑帮势力正在利用城市电网制造混乱的信号",
            "quote": "那是黑帮利用城市电网制造混乱的信号。",
        },
    ]
    _confirmed, review, rows = evidence_status(claimed, content, [], [])
    assert review == []
    assert all(row["status"] == "unsupported_claim" for row in rows)
