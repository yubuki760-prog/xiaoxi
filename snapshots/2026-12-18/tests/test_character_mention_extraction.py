"""角色提及不得把摘要/JSON 的任意中文片段当人物。"""
from __future__ import annotations

from core.character_mention_extraction import extract_context_characters, mentioned_names


def test_real_fragment_list_is_not_extracted_as_characters():
    outline = [{
        "chapter_num": 1,
        "title": "故障的体温",
        "summary": "她在精神恍惚中拼凑出被抹除的记忆碎片。警方介入调查时，她利用直觉掩盖痕迹。",
    }]
    result = extract_context_characters(
        [{"summary": "秋暂时性、中拼凑出、在警员注、入侵的痕、据推导出、旧式机械、过热的阈值"}],
        outline, main_character="沈砚秋",
    )
    assert result == ["沈砚秋"]


def test_structured_supporting_character_still_detected():
    outline = [{
        "summary": "沈砚秋与老陈交换义肢线索",
        "characters": [{"name": "老陈"}, {"name": "沈砚秋"}],
    }]
    result = extract_context_characters([], outline, main_character="沈砚秋")
    assert "老陈" in result
    assert "沈砚秋" in result


def test_quoted_new_name_and_explicit_title_are_allowed():
    assert "林医生" in mentioned_names("林医生摘下手套")
    assert "阿叔" in mentioned_names("“阿叔”留下的承诺")


def test_common_words_are_not_names():
    assert mentioned_names("他转身看向城市的天空，系统发出警报。") == []


def test_structured_card_retrieval_aliases_are_recognized():
    outline = [{
        "summary": "档案修复师林默核查旧案",
        "characters": [{
            "name": "档案修复师",
            "retrieval": {"aliases": ["林默"]},
        }],
    }]
    result = extract_context_characters([], outline)
    assert "林默" in result
    assert "档案修复师" in result
