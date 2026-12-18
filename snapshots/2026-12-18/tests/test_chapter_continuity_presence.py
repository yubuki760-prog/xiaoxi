"""GI-20261212-193335-8d0382：跨章人物在场断点检测（上章在场人物未处置即消失）。

真实模式来源：run_013 第001章结尾刑警在场威胁 → 第002章开头"工作室里只剩"直接独处，
第002章 quality_scores 92/coverage 0.92 未发现该断点。
"""
from __future__ import annotations

from core.chapter_continuity_candidates import (
    detect_continuity_candidates,
    detect_presence_candidates,
)

# run013 真实模式（浓缩构造，保留人物在场与排他句式）
_CH1_TAIL = (
    "男人没有说话，只是静静地看着她，眼神中充满了威胁：“时间不多了，沈小姐。”"
    "沈砚秋深吸一口气，强行压下心中的不安。"
)
_CH2_HEAD = (
    "窗外的雨声像是被某种无形的力量切断，骤然远去。"
    "工作室里只剩下仪器运转的低频嗡嗡声和沈砚秋急促的呼吸。"
)


def _chapters(ch2_head: str = _CH2_HEAD) -> list[dict]:
    return [
        {"number": 1, "content": "沈砚秋在工作室检查人偶。" * 5 + _CH1_TAIL},
        {"number": 2, "content": ch2_head + "她盯着操作台上那枚刚取出的核心芯片。" * 5},
    ]


def test_presence_gap_without_transition_is_detected() -> None:
    findings = detect_presence_candidates(_chapters(), protagonist="沈砚秋")
    kinds = {f["type"] for f in findings}
    assert "character_presence_gap_without_transition" in kinds
    hit = next(f for f in findings if f["type"] == "character_presence_gap_without_transition")
    assert hit["chapter"] == 2
    assert hit["requires_review"] is True
    assert "男人" in hit["issue"]


def test_presence_gap_exempt_when_departure_marked() -> None:
    findings = detect_presence_candidates(
        _chapters("刑警离开后，工作室里只剩下仪器运转的低频嗡嗡声和沈砚秋。"),
        protagonist="沈砚秋",
    )
    assert not [f for f in findings if f["type"] == "character_presence_gap_without_transition"]


def test_presence_gap_exempt_on_scene_change() -> None:
    findings = detect_presence_candidates(
        _chapters("第二天清晨，城东分局的会议室里烟雾缭绕。沈砚秋推门走了进来。"),
        protagonist="沈砚秋",
    )
    assert not [f for f in findings if f["type"] == "character_presence_gap_without_transition"]


def test_no_gap_when_no_other_figure_at_chapter_end() -> None:
    chapters = [
        {"number": 1, "content": "沈砚秋独自检查人偶。" * 8},
        {"number": 2, "content": _CH2_HEAD + "她盯着芯片。" * 5},
    ]
    findings = detect_presence_candidates(chapters, protagonist="沈砚秋")
    assert not [f for f in findings if f["type"] == "character_presence_gap_without_transition"]


def test_presence_findings_wired_into_aggregate_entry() -> None:
    findings = detect_continuity_candidates(_chapters(), protagonist="沈砚秋")
    assert any(f["type"] == "character_presence_gap_without_transition" for f in findings)


def test_named_entities_tracked_via_other_names() -> None:
    chapters = [
        {"number": 1, "content": "周启明把搪瓷杯一搁：" + "他盯着林默。" * 5},
        {"number": 2, "content": "工作室里只剩林默一个人，桌上的搪瓷杯已经凉了。" + "林默翻看登记表。" * 5},
    ]
    findings = detect_presence_candidates(chapters, protagonist="林默", other_names=["周启明"])
    assert any(f["type"] == "character_presence_gap_without_transition" for f in findings)
