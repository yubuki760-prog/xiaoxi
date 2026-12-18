"""未来章核心事件不得在本章提前兑现；只裁决可定位、影响后续的正文证据。"""
from __future__ import annotations

from core.chapter_quality_gateway import evaluate_chapter_quality
from core.outline_boundary_review import (
    adjudicate_outline_boundary,
    future_outline_rows,
    outline_boundary_issues,
)


def _outline():
    return {
        "chapters": [
            {"chapter_num": 2, "title": "本章", "summary": "使用显影液并看见谋杀记忆"},
            {
                "chapter_num": 3,
                "title": "封锁线与黑名单",
                "summary": "安全局以非法持有试剂为由封锁现场，刑警试图销毁证据；沈砚秋拒绝交出样本。",
                "key_scenes": ["警方封锁现场", "拒绝交出样本的谈判"],
            },
        ]
    }


def _parsed(*records):
    return {"reviewed": True, "premature_events": list(records)}


def test_real_chapter_two_police_takeover_and_evidence_destruction_are_blocking():
    content = (
        "门外传来安全局特别行动科专用的封锁信号。\n\n"
        "她点燃了旁边备用的燃料棒。火焰吞噬了工作台，核心芯片在火中裂开。"
    )
    parsed = _parsed({
        "future_chapter": 3,
        "event": "安全局封锁现场并试图取得芯片",
        "quote": "门外传来安全局特别行动科专用的封锁信号。",
        "future_dependency": "第3章才发生警方封锁与样本交接谈判",
        "severity": "blocking",
    }, {
        "future_chapter": 3,
        "event": "唯一证据被烧毁，后续拒绝交出样本失去对象",
        "quote": "火焰吞噬了工作台，核心芯片在火中裂开。",
        "future_dependency": "第3章仍需围绕芯片和样本取证",
        "severity": "blocking",
    })
    result = adjudicate_outline_boundary(parsed, content, 2, _outline())
    assert result["passed"] is False
    assert result["score"] == 40
    assert len(result["outline_boundary_findings"]) == 2
    assert all(item["quote"] in content for item in result["outline_boundary_findings"])

    inspection = {
        "score": 89, "passed": True,
        "checks": {"outline_boundary": result},
    }
    decision = evaluate_chapter_quality(inspection, {}, chapter=2, task_plan={})
    assert decision.passed is False
    assert decision.quality_status == "needs_review"
    assert any("章纲越界" in item for item in decision.mechanical_issues)
    assert outline_boundary_issues(inspection)


def test_dialogue_about_evidence_does_not_confirm_future_discovery_event():
    content = (
        "调查员说：委托人带来的证物已经证实了案件真相。"
        "沈砚秋仍被控制在门口，没有查看现场结构图，也没有推断任何人的藏身处。"
    )
    parsed = _parsed({
        "future_chapter": 3,
        "event": "主角利用修复知识分析现场结构并推断目击者藏身处",
        "quote": "委托人带来的证物已经证实了案件真相",
        "future_dependency": "第4章仍需主角亲自分析现场并找到目击者",
        "severity": "blocking",
    })
    result = adjudicate_outline_boundary(parsed, content, 2, _outline())
    assert result["outline_boundary_findings"] == []
    assert result["unverified_findings"]
    assert result["passed"] is True


def test_quote_not_present_cannot_block_or_drive_rewrite():
    parsed = _parsed({
        "future_chapter": 3, "event": "提前封锁",
        "quote": "正文里根本没有这句话", "severity": "blocking",
    })
    result = adjudicate_outline_boundary(parsed, "她站在门口。", 2, _outline())
    assert result["passed"] is True
    assert result["outline_boundary_findings"] == []
    assert result["unverified_findings"]
    assert "章纲越界" not in result["issue"]


def test_threat_and_approach_are_not_completed_future_event():
    content = "门外的人威胁说安全局正在路上，她握紧芯片，还没有开门。"
    parsed = _parsed({
        "future_chapter": 3, "event": "安全局封锁现场",
        "quote": "安全局正在路上", "severity": "advisory",
    })
    result = adjudicate_outline_boundary(parsed, content, 2, _outline())
    assert result["passed"] is True
    assert result["outline_boundary_findings"] == []
    assert result["advisory_findings"]


def test_future_scene_outline_language_copied_into_prose_is_deterministic_breach():
    outline = {"chapters": [
        {"chapter_num": 3, "summary": "被调查员定性为嫌疑人"},
        {"chapter_num": 4, "summary": "她在暴雨中穿过巷道，根据建筑图纸推断目击者藏身处",
         "key_scenes": ["依据建筑图纸分析现场结构", "暴雨中的废弃巷道潜行"]},
    ]}
    content = (
        "她撞开书架，冲进雨幕。雨水冲刷街道的细节描写：泥水混合着油污在积水中流淌。"
        "她拖着湿发在废弃巷道与霓虹废墟之间穿行，随后依据建筑图纸分析现场结构，"
        "推断出目击者可能的藏身处。"
    )
    result = adjudicate_outline_boundary(_parsed(), content, 3, outline)
    assert result["passed"] is False
    assert result["outline_boundary_findings"]
    finding = result["outline_boundary_findings"][0]
    assert finding["source"] == "deterministic_future_scene_echo"
    assert finding["future_chapter"] == 4
    assert finding["quote"] in content


def test_common_rain_and_running_words_do_not_prove_future_chapter_breach():
    outline = {"chapters": [
        {"chapter_num": 3, "summary": "对峙"},
        {"chapter_num": 4, "summary": "雨巷潜行并推断目击者藏身处",
         "key_scenes": ["依据建筑图纸分析现场结构", "暴雨中的废弃巷道潜行"]},
    ]}
    content = "窗外下起暴雨，她在门口与调查员对峙，没有离开修复室，也没有分析任何建筑图纸。"
    result = adjudicate_outline_boundary(_parsed(), content, 3, outline)
    assert result["passed"] is True
    assert result["outline_boundary_findings"] == []


def test_no_future_outline_is_not_applicable_not_fake_pass():
    result = adjudicate_outline_boundary({"premature_events": []}, "正文", 8, _outline())
    assert result["evaluation_status"] == "not_applicable"
    assert result["not_applicable"] is True
    assert future_outline_rows(_outline(), 8) == []


def test_invalid_response_is_explicitly_unevaluated():
    class _Host:
        def _log(self, *args, **kwargs):
            pass

        def _call_model(self, *args, **kwargs):
            return {}

    from core.outline_boundary_review import check_outline_boundary_ai

    result = check_outline_boundary_ai(_Host(), "正文", 2, _outline())
    assert result["passed"] is False
    assert result["score"] is None
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "invalid_response"


def test_clean_review_does_not_block_high_score_chapter():
    result = adjudicate_outline_boundary(_parsed(), "她使用试剂并看见谋杀记忆。", 2, _outline())
    decision = evaluate_chapter_quality(
        {"score": 89, "passed": True, "checks": {"outline_boundary": result}},
        {}, chapter=2, task_plan={},
    )
    assert decision.passed is True
    assert decision.quality_status == "passed"


def _final_chapter_outline():
    return {"chapters": [{
        "chapter_num": 3,
        "title": "更正一页",
        "summary": "旧案定性错误被纠正，他在卷宗销毁前完成记录更正与归档。",
        "key_scenes": [
            "林默确认从未失踪，旧案意外定性随之被推翻。",
            "林默在浸水卷宗销毁前正式入档，完成记录更正与归档。",
        ],
    }]}




