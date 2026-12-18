"""终审聚合必须保留候选与覆盖限制，不能把正则未命中写成全书无冲突。"""
from __future__ import annotations

import json

from core.continuity_candidate_audit import attach_continuity_candidates


def test_timeline_payload_gets_real_candidate_and_stays_partial(tmp_path):
    chapters = [
        {"number": 1, "content": "当天深夜，她关灯。"},
        {"number": 2, "content": "同一天清晨，她走进店里。"},
    ]
    payload = {"findings": [], "coverage_complete": True, "quality_status": "passed"}
    attach_continuity_candidates("timeline", payload, chapters, tmp_path)
    assert len(payload["findings"]) == 1
    assert payload["quality_status"] == "needs_review"
    assert payload["verified"] is False
    assert payload["text_candidate_checks"][0]["coverage_complete"] is False


def test_knowledge_candidates_require_same_sentence_claim_about_evidence(tmp_path):
    samples = [
        "如果确认赵铭的换气异常是卡组问题，教练组就会重新考虑首发名单。",
        "版本日志里找不到对应条目。她知道注销账号的帖子会被归档。",
        "调查组不认队友的证词。林越说：我知道找谁。",
        "苏敏说公司会查证词。林越说：查清楚了对谁都好。",
        "陈砚回复：你的证词起作用了。林越知道补偿方案已经下来。",
    ]
    for index, content in enumerate(samples, start=1):
        payload = {"findings": []}
        attach_continuity_candidates(
            "characters", payload, [{"number": index, "content": content}], tmp_path,
        )
        assert not [
            item for item in payload["findings"]
            if item["type"] == "knowledge_without_acquisition"
        ], (index, payload["findings"])

    payload = {"findings": []}
    attach_continuity_candidates(
        "characters", payload,
        [{"number": 8, "content": "她已经确认日志里记录了交易名单。"}], tmp_path,
    )
    assert any(item["type"] == "knowledge_without_acquisition" for item in payload["findings"])


def test_planned_message_time_is_not_narrative_time_reversal(tmp_path):
    chapters = [
        {"number": 11, "content": "傍晚，他们离开训练馆。"},
        {"number": 12, "content": (
            "九点四十的时候，手机响了。林越接起受伤通知。"
            "他此前发消息：上午不去场地了，帮我取消十点的预约。"
            "下午，他把报告送到办公室。"
        )},
    ]
    payload = {"findings": []}
    attach_continuity_candidates("timeline", payload, chapters, tmp_path)
    assert not [item for item in payload["findings"] if item["type"] == "time_reversal_without_transition"]


def test_real_narrative_time_reversal_remains_review_candidate(tmp_path):
    chapters = [
        {"number": 11, "content": "傍晚，他们离开训练馆。"},
        {"number": 12, "content": "清晨，林越独自回到空无一人的训练馆。"},
    ]
    payload = {"findings": []}
    attach_continuity_candidates("timeline", payload, chapters, tmp_path)
    assert any(item["type"] == "time_reversal_without_transition" for item in payload["findings"])


def test_project_audit_candidate_findings_promote_overall_needs_review(tmp_path):
    from core.book_final_audit import run_project_audit

    content = (
        "沈砚秋心想：这份日志足以证明一切。"
        "她没有取得任何录音，却已经知道全部真相。"
        "第二天清晨，她走进维修间。"
    )
    chapters = [{"number": 1, "title": "第一章", "content": content}]
    result = run_project_audit(tmp_path, chapters=chapters)
    assert result.status == "needs_review"
    assert result.findings
    assert any(item.get("requires_review") for item in result.findings)


def test_character_audit_uses_project_names_for_pov(tmp_path):
    (tmp_path / "project_plan.json").write_text(json.dumps({
        "main_character": "沈砚秋", "characters": [{"name": "老陈"}],
    }), encoding="utf-8")
    chapters = [{"number": 1, "content": "沈砚秋看向老陈。老陈心想，这事不能说。"}]
    payload = {"findings": []}
    attach_continuity_candidates("characters", payload, chapters, tmp_path)
    assert any(item["type"] == "third_person_limited_pov" for item in payload["findings"])
