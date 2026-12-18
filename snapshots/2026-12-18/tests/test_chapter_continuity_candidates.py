"""时间/地点/第三人称限知候选必须可定位，并豁免合法转场与倒叙。"""
from __future__ import annotations

from core.chapter_continuity_candidates import (
    detect_location_candidates,
    detect_pov_candidates,
    detect_time_candidates,
)


def _quote_found(finding, chapters):
    content = chapters[finding["chapter"]]
    start, end = finding["char_start"], finding["char_end"]
    assert content[start:end] == finding["quote"]


def test_same_time_different_location_is_candidate_but_travel_is_exempt():
    chapters = {
        1: "沈砚秋在维修间里检查义肢。与此同时，门外雨声不停。",
        2: "同一时刻，沈砚秋站在地下掩体里看着芯片。",
    }
    findings = detect_location_candidates([
        {"number": 1, "content": chapters[1]},
        {"number": 2, "content": chapters[2]},
    ], protagonist="沈砚秋")
    assert findings and findings[0]["chapter"] == 2
    _quote_found(findings[0], chapters)

    chapters[2] = "同一时刻，沈砚秋穿过应急通道，乘车赶到地下掩体。"
    assert detect_location_candidates([
        {"number": 1, "content": chapters[1]},
        {"number": 2, "content": chapters[2]},
    ], protagonist="沈砚秋") == []


def test_explicit_flashback_time_reversal_is_not_flagged():
    chapters = [
        {"number": 1, "content": "当天深夜，沈砚秋回到公寓。"},
        {"number": 2, "content": "三天前的清晨，沈砚秋第一次见到那只义肢。"},
    ]
    assert detect_time_candidates(chapters) == []
    chapters[1]["content"] = "同一天清晨，沈砚秋站在掩体里。"
    findings = detect_time_candidates(chapters)
    assert findings and findings[0]["type"] == "time_reversal_without_transition"


def test_next_morning_after_night_is_not_time_reversal():
    chapters = [
        {"number": 1, "content": "深夜，她关掉工作室的灯。"},
        {"number": 2, "content": "第二天清晨，她再次打开店门。"},
    ]
    assert detect_time_candidates(chapters) == []


def test_nonadjacent_chapter_does_not_inherit_earlier_time_of_day():
    chapters = [
        {"number": 3, "content": "下午，周启明给她发来了场地消息。"},
        {"number": 12, "content": "上午七点四十三分，她走进赛场。"},
    ]
    assert detect_time_candidates(chapters) == []


def test_third_person_limited_other_inner_thought_is_candidate():
    content = "沈砚秋看向老陈。老陈心想，这件事绝不能让她知道。"
    findings = detect_pov_candidates(
        [{"number": 1, "content": content}], protagonist="沈砚秋", other_names=["老陈"],
    )
    assert findings and findings[0]["type"] == "third_person_limited_pov"
    assert findings[0]["chapter"] == 1
    _quote_found(findings[0], {1: content})


def test_spoken_or_inferred_other_mental_state_is_exempt():
    content = "老陈说：“我知道这件事。”沈砚秋看得出来，他似乎很紧张。"
    assert detect_pov_candidates(
        [{"number": 1, "content": content}], protagonist="沈砚秋", other_names=["老陈"],
    ) == []
