"""测试：core.project_guidance_pack（题材软化改革 P0 · 项目指导包）。

契约覆盖（设计稿 test_output/设计_题材软化为动态指导.md §1.1）：
- 生成：LLM 成功 → source="llm"；LLM 失败/解析失败 → 兜底包 source="fallback"（N3 显式标注）
- 空包零行为变化（N6）：render_guidance_block(None/空) == ""
- N1：用户原话进 user_requests 原样留痕，refresh 永不覆盖用户字段
- 落盘往返：<project>/02_设定/创作指导包.json
LLM 一律打桩（tests/conftest.py 网络监工：测试期间外网访问 = 失败）。
"""
import json

import pytest

from core.project_guidance_pack import (
    build_fallback_guidance_pack,
    build_guidance_pack,
    load_guidance_pack,
    refresh_guidance_pack,
    render_guidance_block,
    save_guidance_pack,
)


def _fake_llm_factory(content):
    def _fake(messages, model=None, temperature=0.7):
        return {"content": content}
    return _fake


def test_fallback_pack_marked_and_user_prompt_preserved():
    """兜底包必须显式标注 source="fallback"，且用户原话原样留痕（N1/N3）。"""
    pack = build_fallback_guidance_pack(user_prompt="不要金手指", genre_label="都市悬疑")
    assert pack["source"] == "fallback", "兜底包必须显式标注 fallback，不得伪装正常"
    assert pack["genre_label"] == "都市悬疑"
    assert "不要金手指" in pack["user_requests"], "用户原话必须原样进 user_requests（N1）"
    for key in ("narrative_guidance", "worldview_guidance", "character_guidance"):
        assert isinstance(pack[key], str) and pack[key], f"{key} 兜底必须有中性通用指导"


def test_render_empty_pack_is_empty_string():
    """空包/缺失包渲染为空串 = 零行为变化（N6 存量工程兼容）。"""
    assert render_guidance_block(None) == ""
    assert render_guidance_block({}) == ""
    assert render_guidance_block({"source": "llm"}) == ""


def test_render_fallback_contains_explicit_annotation():
    """兜底包渲染必须带「兜底」显式标注（N3）。"""
    pack = build_fallback_guidance_pack(user_prompt="写一本悬疑")
    block = render_guidance_block(pack)
    assert block, "兜底包有指导内容时必须渲染出块"
    assert "兜底" in block, "兜底生成必须在渲染块中显式标注"
    assert "创作指导" in block


def test_save_load_roundtrip(tmp_path):
    """落盘往返一致：<project>/02_设定/创作指导包.json。"""
    pack = build_fallback_guidance_pack(user_prompt="科幻+悬疑混写", genre_label="科幻,悬疑")
    assert save_guidance_pack(str(tmp_path), pack) is True
    assert (tmp_path / "02_设定" / "创作指导包.json").exists()
    loaded = load_guidance_pack(str(tmp_path))
    assert loaded == pack, "save→load 往返必须一致（冻结可复现的前提）"


def test_load_missing_returns_none():
    """无包工程 load 返回 None（消费方按 N3/N6 走兜底，不报错）。"""
    assert load_guidance_pack("") is None
    assert load_guidance_pack("Z:/no/such/project_dir") is None


def test_build_llm_success_source_llm(monkeypatch):
    """LLM 成功 → source="llm"，字段解析正确，用户原话仍留痕（N1）。"""
    llm_json = json.dumps({
        "narrative_guidance": "慢热推进，悬念按章递进",
        "worldview_guidance": "设定匀放",
        "character_guidance": "以动作见人",
        "avoid": ["避免说教"],
        "emphasize": ["伏笔回收"],
        "user_requests": ["要点A"],
    }, ensure_ascii=False)
    monkeypatch.setattr("core.config.call_ollama_safe", _fake_llm_factory(llm_json))
    pack = build_guidance_pack("不要金手指", genre_label="都市悬疑", style_keywords=["冷硬"])
    assert pack["source"] == "llm"
    assert pack["narrative_guidance"] == "慢热推进，悬念按章递进"
    assert pack["worldview_guidance"] == "设定匀放"
    assert pack["character_guidance"] == "以动作见人"
    assert pack["avoid"] == ["避免说教"]
    assert pack["emphasize"] == ["伏笔回收"]
    assert "不要金手指" in pack["user_requests"], "用户原话不得被 LLM 提取结果覆盖（N1）"
    assert "要点A" in pack["user_requests"]
    assert pack["style_keywords"] == ["冷硬"]
    assert pack["frozen"] is True


@pytest.mark.allow_quiet_fallback(reason="验证 N3 兜底机制本身：LLM 失败/解析失败必须显式落兜底包")
def test_build_llm_failure_degrades_to_fallback(monkeypatch):
    """LLM 调用失败/解析失败 → 自动落兜底包且 source="fallback"（N3，不抛异常）。"""
    def _boom(messages, model=None, temperature=0.7):
        raise RuntimeError("LLM 不可用")

    monkeypatch.setattr("core.config.call_ollama_safe", _boom)
    pack = build_guidance_pack("写本都市", genre_label="都市")
    assert pack["source"] == "fallback"
    assert pack["genre_label"] == "都市"

    monkeypatch.setattr("core.config.call_ollama_safe", _fake_llm_factory("这不是JSON{{{"))
    pack2 = build_guidance_pack("写本都市")
    assert pack2["source"] == "fallback", "解析失败也必须显式落兜底，不得返回半成品"


def test_refresh_preserves_user_edits_and_appends(monkeypatch):
    """refresh 只增改 avoid/emphasize 与 user_requests，用户手改字段永不动（N1/R5）。"""
    pack = build_fallback_guidance_pack(user_prompt="第一版要求", genre_label="都市")
    pack["narrative_guidance"] = "用户手改的叙事指导"  # 模拟用户直接编辑 JSON
    pack["avoid"] = ["原有禁忌"]

    monkeypatch.setattr(
        "core.config.call_ollama_safe",
        _fake_llm_factory(json.dumps({"avoid": ["不要金手指", "原有禁忌"], "emphasize": ["多写日常"]}, ensure_ascii=False)),
    )
    out = refresh_guidance_pack("", "不要金手指", pack)
    assert out["narrative_guidance"] == "用户手改的叙事指导", "用户手改字段不得被覆盖（N1）"
    assert "原有禁忌" in out["avoid"], "既有 avoid 不得丢失"
    assert "不要金手指" in out["avoid"], "新需求要点追加进 avoid"
    assert "多写日常" in out["emphasize"]
    assert "第一版要求" in out["user_requests"], "历史用户话语保留"
    assert "不要金手指" in out["user_requests"], "新用户话语追加留痕"
