"""近形姓名候选不能把对话短语、比赛轮次当成人物命名漂移。"""
from __future__ import annotations

from core.chapter_continuity_prompt import _drift_pair, semantic_continuity_candidates


def _chapter(number: int, content: str):
    return {"number": number, "content": content}


def test_dialogue_and_round_words_are_not_name_pairs():
    dialogue = "你说。你说。你说。你说。你知。你都。你写。"
    rounds = "第三轮。第三轮。第三轮。第三轮。第二轮。第二轮。第一轮。第一轮。第一轮。"
    for left, right in (("你说", "你知"), ("你说", "你都"), ("你说", "你写")):
        assert _drift_pair(left, right, dialogue) is None, (left, right)
    for left, right in (("第一轮", "第二轮"), ("第二轮", "第三轮"), ("第一轮", "第三轮")):
        assert _drift_pair(left, right, rounds) is None, (left, right)


def test_real_run_round_and_dialogue_paragraphs_do_not_emit_character_drift():
    chapters = [
        _chapter(1, "第三轮打完了。第一轮三帧，第二轮三帧，第三轮七帧。"),
        _chapter(8, "你说‘启明我借你号试个东西’。你都被停赛了。\n“你说。”林越顿了一下。"),
        _chapter(11, "第一轮结束他领先。第二轮系统切换。第三轮开始，气息在中段变了。"),
        _chapter(20, "第一轮结束各得一分。第三轮哨响，林越放慢换气。"),
    ]
    findings = [
        item for item in semantic_continuity_candidates(chapters)["findings"]
        if item["code"] == "character_name_drift_candidate"
    ]
    assert findings == []


def test_shared_person_name_boundary_matches_existing_auditor():
    from core.setting_consistency_auditor import (
        SettingConsistencyAuditor,
        is_valid_person_name_candidate,
    )

    for name in ("沈薇", "沈雁", "林越", "周启明", "你说", "第一轮", "他们", "心里"):
        expected = SettingConsistencyAuditor()._is_valid_name_candidate(name, {})
        assert is_valid_person_name_candidate(name, {}) is expected


def test_real_near_name_typo_still_emits_located_candidate():
    chapters = [_chapter(6, "沈薇接过耳机。沈薇整理名单。沈薇把地址写下来。沈雁约了她明天见面。")]
    findings = [
        item for item in semantic_continuity_candidates(chapters)["findings"]
        if item["code"] == "character_name_drift_candidate"
    ]
    assert len(findings) == 1
    assert {findings[0]["subject"], findings[0]["alias"]} == {"沈薇", "沈雁"}
    assert findings[0]["evidence"]
