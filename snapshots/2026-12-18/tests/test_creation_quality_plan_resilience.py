"""P367: 创建期卷纲/势力 LLM 坏行与数量边界不得污染作品设定。"""
from __future__ import annotations

import json

from core import project_creation_quality_enhancer as enhancer


def test_fallback_volume_count_normalization():
    for value in (None, "bad", -3, 0, True):
        plan = enhancer._get_fallback_volume_plan(value, "都市")
        assert len(plan) == 5
    assert len(enhancer._get_fallback_volume_plan(2, "都市")) == 3
    assert len(enhancer._get_fallback_volume_plan(4, "都市")) == 4
    assert len(enhancer._get_fallback_volume_plan(8, "都市")) == 5


def test_fallback_factions_count_normalization():
    for value in (None, "bad", -1, 0, True):
        assert len(enhancer._get_fallback_factions(value, "都市")) == 4
    assert len(enhancer._get_fallback_factions(2, "都市")) == 2
    assert len(enhancer._get_fallback_factions(99, "都市")) == 4


def test_llm_volume_rows_filtered_and_padded(monkeypatch):
    raw = json.dumps({"volumes": [
        None, 7, {}, {"title": "只有标题"},
        {"volume_num": 1, "title": "风起", "core_event": "事件", "theme": "成长"},
        {"volume_num": "bad", "title": "第二卷", "core_event": "推进", "theme": "冲突"},
    ]}, ensure_ascii=False)
    monkeypatch.setattr(enhancer, "_call_llm_safe", lambda *args, **kwargs: raw)
    plan = enhancer.generate_concrete_volume_plan("都市", total_volumes=5)
    assert len(plan) == 5
    assert all(isinstance(row, dict) and row.get("title") for row in plan)
    assert plan[0]["title"] == "风起"
    assert all(isinstance(row.get("volume_num"), int) for row in plan)


def test_llm_faction_rows_filtered_and_padded(monkeypatch):
    raw = json.dumps({"factions": [
        None, [], {"name": "有效势力", "type": "中立", "core_idea": "理念", "stance": "灰色"},
        {"name": None}, {"core_idea": "无名"},
    ]}, ensure_ascii=False)
    monkeypatch.setattr(enhancer, "_call_llm_safe", lambda *args, **kwargs: raw)
    factions = enhancer.generate_concrete_factions("都市", count=4)
    assert len(factions) == 4
    assert all(row.get("name") for row in factions)
    assert factions[0]["name"] == "有效势力"


def test_non_mapping_llm_json_uses_fallback(monkeypatch):
    monkeypatch.setattr(enhancer, "_call_llm_safe", lambda *args, **kwargs: "[]")
    assert len(enhancer.generate_concrete_volume_plan("都市", 5)) == 5
    assert len(enhancer.generate_concrete_factions("都市", 4)) == 4


def test_enhance_non_dict_spec_and_prompt(monkeypatch):
    monkeypatch.setattr(enhancer, "_call_llm_safe", lambda *args, **kwargs: "")
    enhanced = enhancer.enhance_spec_with_quality_content(None, None)
    assert isinstance(enhanced, dict)
    assert enhanced["_quality_enhanced"] is True
