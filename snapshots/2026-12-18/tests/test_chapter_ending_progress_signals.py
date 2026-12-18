"""章末空泛推进检测使用独立窗口且不误读旧发现"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from core.chapter_text_risk_signals import analyze_text_risks
from tests.test_chapter_text_risk_signals import REWRITTEN, VAGUE_ENDING


def test_ending_window_is_about_350_non_whitespace_chars_and_excludes_old_discovery():
    old_discovery = "她在档案室发现了一份新的名单。"
    neutral_padding = "夜色沉下去，楼道里没有声音。" * 30
    report = analyze_text_risks(
        old_discovery + neutral_padding + VAGUE_ENDING,
        chapter=4, previous_chapters={},
    )
    assert len(report["advisory_findings"]) == 1
    assert report["advisory_findings"][0]["window_non_whitespace_chars"] == 350
    assert "名单" not in report["advisory_findings"][0]["evidence"]


def test_existing_previous_chapter_with_only_short_paragraphs_is_not_read_error(tmp_path):
    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    (chapter_dir / "正文.md").write_text("短短一句。", encoding="utf-8")
    report = analyze_text_risks(REWRITTEN, chapter=2, project_dir=str(tmp_path))
    assert report["status"] == "executed"
    assert report["previous_source_error"] is None
    assert report["previous_chapters_checked"] == [1]


def test_real_prologue_summary_is_not_masked_by_earlier_decision():
    from core.chapter_text_risk_signals import analyze_text_risks

    text = (
        "沈砚秋戴上手套，拿起义肢的记录板。她决定继续追查这批记忆的来源。"
        "“我会查清楚的。”她看着手中的金属，眼神坚定。"
        "窗外的雨渐渐小了。案件才刚刚拉开序幕，而她已经站在了风暴的中心。"
    )
    report = analyze_text_risks(text, chapter=1)
    findings = report["advisory_findings"]
    assert any(item["type"] == "ending_progress_review" for item in findings)


def test_real_journey_just_beginning_is_not_masked_by_running_action():
    from core.chapter_text_risk_signals import analyze_text_risks

    text = (
        "她推开后门，冲进暴雨，身后的无人机追了上来。"
        "她不知道前方等待着什么，只知道义肢里的记忆催促她去地下掩体。"
        "在这个被算法和监控笼罩的城市里，一个高敏感个体的逃亡之旅，才刚刚开始。"
    )
    report = analyze_text_risks(text, chapter=1)
    assert any(item["type"] == "ending_progress_review" for item in report["advisory_findings"])


def test_generic_summary_before_wellmeaning_but_no_new_event_dialogue_is_flagged():
    text = (
        "她抓起显影液，启动隔离程序。窗外的雨势更大了。"
        "她知道，这场修复工作才刚刚开始，而结局早已不是她一个人能决定的。\n\n"
        "“别怕。”她对那个被困在数据流里的人偶说道，“我会把你说出来的。”"
    )
    report = analyze_text_risks(text, chapter=1)
    assert any(item["type"] == "ending_progress_review" for item in report["advisory_findings"])


def test_concrete_final_discovery_is_not_generic_epilogue():
    from core.chapter_text_risk_signals import analyze_text_risks

    text = (
        "她翻开档案最后一页，发现死者姓名旁写着自己的编号。"
        "门外随即响起三下敲门声，门把手缓缓转动。"
    )
    report = analyze_text_risks(text, chapter=1)
    assert not any(item["type"] == "ending_progress_review" for item in report["advisory_findings"])
