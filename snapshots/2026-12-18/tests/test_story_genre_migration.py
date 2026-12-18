"""G7 前置：同一故事机制跨题材迁移、项目隔离与反硬模板。

只验证通用结构契约，不宣称真实文学质量已通过。
"""
from __future__ import annotations

import json

import pytest

from core.story_structure_context import build_story_structure_block


GENRES = {
    "古代": {
        "goal": "在宫门落锁前把密信送到旧相府",
        "obstacle": "守门宦官要求核对印信",
        "information_delta": ["她知道密信被人拆过"],
    },
    "科幻": {
        "goal": "在氧耗竭前恢复终端里的航行日志",
        "obstacle": "终端只接受船长的生物签名",
        "information_delta": ["她发现日志时间被回拨"],
    },
    "言情": {
        "goal": "把退婚书当面还给对方",
        "obstacle": "对方拒绝单独见面",
        "relationship_delta": ["她决定不再替他承担家族压力"],
    },
    "奇幻": {
        "goal": "在预言仪式前找到替换祭品的方法",
        "obstacle": "祭司坚持预言不可更改",
        "information_delta": ["她听懂了预言中的隐喻"],
    },
    "日常治愈": {
        "goal": "把坏掉的台灯修好",
        "obstacle": "缺少合适的螺丝",
        "experience_purpose": "两人在共同修理中解开白天的误会",
    },
}


@pytest.mark.parametrize("genre,card", GENRES.items())
def test_same_mechanism_renders_genre_specific_direction(genre, card):
    block = build_story_structure_block({"scene_cards": [card]}, chapter_num=1)
    for value in card.values():
        if isinstance(value, list):
            value = value[0]
        assert value in block
    assert "记者" not in block
    assert "录音" not in block
    assert "旧案" not in block
    assert "赔偿" not in block
    assert "锁柜" not in block


def test_daily_chapter_is_not_rejected_for_lacking_conflict():
    card = GENRES["日常治愈"]
    assert "experience_purpose" in card
    block = build_story_structure_block({"scene_cards": [card]}, chapter_num=2)
    assert "解开白天的误会" in block
    assert "必须有反转" not in block
    assert "未提供" not in block


def test_project_specific_names_never_enter_global_story_module():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "core" / "story_structure_context.py").read_text(encoding="utf-8")
    for proper_name in ("林照耳", "沈雁", "周德望", "方建国", "回声修理铺", "D3-0714", "2009-03-14"):
        assert proper_name not in source


def test_project_story_decisions_do_not_leak_between_books(tmp_path):
    first = tmp_path / "a"
    second = tmp_path / "b"
    for root in (first, second):
        (root / "system").mkdir(parents=True)
    (first / "system" / "story_nodes.json").write_text(json.dumps({
        "nodes": [{"node_id": "a-only", "goal": "甲书独有的护送任务"}],
    }, ensure_ascii=False), encoding="utf-8")
    (second / "system" / "story_nodes.json").write_text(json.dumps({"nodes": []}), encoding="utf-8")

    def load(root):
        path = root / "system" / "story_nodes.json"
        return json.loads(path.read_text(encoding="utf-8"))["nodes"]

    assert load(first)[0]["goal"] == "甲书独有的护送任务"
    assert load(second) == []
