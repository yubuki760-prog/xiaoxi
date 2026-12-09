# -*- coding: utf-8 -*-
"""D20 回归：ChapterGenerator._call_model_with_timeout 的 options 桥接契约。

根因（run6 实锤 2026-12-03）：plot_arc_generator._call_llm_for_continuation 传
options={"temperature","top_p","num_predict","num_ctx"} → _call_model_with_timeout
曾用 `self._call_model(prompt, **options)` 展开传参，而 _call_model 签名不收
top_p/num_ctx → TypeError，剧情弧生成 0 章失败降级单章（fallback_trace #2）。

契约（架构级修复口径）：options 是 dict 契约，整体传给 _call_model(options=options)，
由 merged_options 合并后透传 call_ollama_safe；top_p/num_ctx 等扩展键必须原样到达。
"""
from __future__ import annotations

import pytest

from core.chapter_generator import ChapterGenerator


OPTIONS = {"temperature": 0.75, "top_p": 0.95, "num_predict": 8192, "num_ctx": 32000}


@pytest.fixture
def gen():
    return ChapterGenerator()


def _patch_call_ollama_safe(monkeypatch, captured: dict):
    import core.chapter_generator as cg_mod

    def fake_call_ollama_safe(payload, timeout=None, options=None, **kw):
        captured["payload"] = payload
        captured["timeout"] = timeout
        captured["options"] = options
        return {"content": "ok"}

    monkeypatch.setattr(cg_mod, "call_ollama_safe", fake_call_ollama_safe)


def test_with_timeout_options_no_typeerror(monkeypatch, gen):
    """含 top_p/num_ctx 的 options 不得抛 TypeError（run6 报错原文即 TypeError）。"""
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    out = gen._call_model_with_timeout("测试提示", options=dict(OPTIONS))
    assert out == "ok"


def test_options_keys_reach_call_ollama_safe(monkeypatch, gen):
    """top_p/num_ctx 必须原样透传到 call_ollama_safe 的 options。"""
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    gen._call_model_with_timeout("p", options=dict(OPTIONS))
    opts = captured["options"]
    assert opts.get("top_p") == 0.95
    assert opts.get("num_ctx") == 32000
    assert opts.get("num_predict") == 8192


def test_options_temperature_override(monkeypatch, gen):
    """options 里的 temperature/num_predict 覆盖签名默认值。"""
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    gen._call_model_with_timeout("p", options=dict(OPTIONS))
    opts = captured["options"]
    assert opts.get("temperature") == 0.75


def test_options_none_backward_compat(monkeypatch, gen):
    """options=None 时保持旧默认（temperature=0.7, num_predict=16000），无扩展键。"""
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    out = gen._call_model_with_timeout("p")
    assert out == "ok"
    opts = captured["options"]
    assert opts.get("temperature") == 0.7
    assert opts.get("num_predict") == 16000


def test_plot_arc_continuation_real_bridge(monkeypatch, gen):
    """剧情弧续写调用链端到端：_call_llm_for_continuation 不抛、内容返回。"""
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    from core.plot_arc_generator import PlotArcGenerator

    arc_gen = PlotArcGenerator(chapter_generator=gen)
    out = arc_gen._call_llm_for_continuation("续写提示", task_plan={})
    assert out == "ok"
    assert captured["options"].get("top_p") == 0.95
