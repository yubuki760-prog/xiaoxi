# -*- coding: utf-8 -*-
"""D13 回归：主角改名必须级联更新 spec 内所有引用。

实测（run3/run5）：`_maybe_upgrade_protagonist_name` 只改 `main_character`（陈默→沈砚舟），
characters / world_setting / core_details 等仍留旧名 → 大纲、设定卡片、质检角色一致性
全部按旧名生成/校验 → 正文用新名被质检判硬性冲突（合格 0/1 的真实来源之一）。
"""
import json

import pytest

import core.project_creation_quality_enhancer as enh


def _base_spec():
    return {
        "title": "夜班车",
        "genre": "都市悬疑",
        "main_character": "陈默",  # 套路名 → 会触发去套路化改名
        "characters": [{"name": "陈默", "role": "主角", "desc": "夜班出租车司机陈默"}],
        "world_setting": "陈默是沉默寡言的中年夜班出租车司机。",
        "core_details": ["陈默有不愿提及的过往", "陈默习惯观察乘客"],
        "total_word_count": 5000,
        "words_per_chapter": 2500,
    }


@pytest.fixture
def _stub_llm(monkeypatch):
    """名字生成固定为「沈砚舟」；其余 LLM 调用返回空 → 各模块走确定性兜底（不联网）。"""
    monkeypatch.setattr(enh, "generate_quality_protagonist_name", lambda *a, **k: ["沈砚舟"])
    monkeypatch.setattr(enh, "_call_llm_safe", lambda *a, **k: None)


def test_protagonist_rename_cascades_to_all_references(_stub_llm):
    out = enh.enhance_spec_with_quality_content(_base_spec(), "都市悬疑短篇，主角是夜班出租车司机")

    assert out["main_character"] == "沈砚舟"
    assert "陈默" not in json.dumps(out, ensure_ascii=False), "spec 内不得残留旧主角名"
    assert out["characters"][0]["name"] == "沈砚舟"
    assert "沈砚舟" in out["world_setting"]
    assert all("陈默" not in d for d in out["core_details"])


def test_non_cliche_name_not_renamed(_stub_llm):
    spec = _base_spec()
    spec["main_character"] = "沈砚舟"
    spec["characters"] = [{"name": "沈砚舟", "role": "主角"}]
    out = enh.enhance_spec_with_quality_content(spec, "都市悬疑短篇")
    assert out["main_character"] == "沈砚舟"


def test_user_specified_cliche_name_is_respected(_stub_llm):
    """D19：用户明确指定「主角叫陈默」时不得改名（尊重用户意图，降低套路化强制要求）。"""
    spec = _base_spec()
    out = enh.enhance_spec_with_quality_content(spec, "都市悬疑短篇，主角叫陈默，夜班出租车司机")
    assert out["main_character"] == "陈默"
    assert out["characters"][0]["name"] == "陈默"


def test_minimal_creation_uses_single_naming_point(monkeypatch):
    """D19 源头：信息不足补齐时不得注入默认套路名池，应由唯一命名点生成。"""
    import core.ai_controller as ac

    monkeypatch.setattr(enh, "generate_quality_protagonist_name", lambda *a, **k: ["沈砚舟"])
    monkeypatch.setattr(ac, "_generate_default_protagonist_name", lambda *a, **k: "陈默")

    merged = {"genre": "都市悬疑", "title": "夜班车"}
    genre, main_character = ac._minimal_creation_identity(merged, "写个都市悬疑，主角是夜班出租车司机")
    assert genre == "都市悬疑"
    assert main_character == "沈砚舟", "缺失姓名时应由质量命名器生成，而不是从套路名池注入"
