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


def test_quality_rewrite_timeout_is_forwarded(monkeypatch, gen):
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    gen._call_model_with_timeout("p", options={"num_predict": 2000}, timeout=900)
    assert captured["timeout"] == 900
    assert captured["options"]["num_predict"] == 2000


def test_normal_generation_keeps_default_timeout(monkeypatch, gen):
    captured: dict = {}
    _patch_call_ollama_safe(monkeypatch, captured)
    gen._call_model_with_timeout("p")
    assert captured["timeout"] == 2400


def _prepare_critic(monkeypatch, gen, fake_call):
    import core.config as config_mod
    monkeypatch.setattr(config_mod, "call_ollama_safe", fake_call)
    monkeypatch.setattr(gen, "_extract_story_from_llm", lambda text: text)
    monkeypatch.setattr(gen, "_log", lambda *args, **kwargs: None)


def _run_critic(gen, *, candidate=False):
    plan = {"core_details": ["异常感知有代价"], "_quality_candidate_draft": candidate}
    return gen._ghc_validate_content(1, "p", "完整正文" * 500, plan, {"title": "1"}, 2500, False)


def test_quality_candidate_skips_legacy_critic_and_defers_to_gateway(monkeypatch, gen):
    calls = []
    def fake_call(*args, **kwargs):
        calls.append(kwargs)
        return {"content": '{"is_valid": true}'}
    _prepare_critic(monkeypatch, gen, fake_call)
    critic = _run_critic(gen, candidate=True)["critic_result"]
    assert calls == []
    assert (critic["not_evaluated"], critic["passed"], critic["evaluation_status"]) == (
        True, None, "deferred_to_quality_gateway")


def test_legacy_critic_has_wall_clock_budget_and_timeout_is_not_pass(monkeypatch, gen):
    captured = {}
    def fake_call(*args, **kwargs):
        captured.update(kwargs)
        raise TimeoutError("wall clock exceeded")
    _prepare_critic(monkeypatch, gen, fake_call)
    critic = _run_critic(gen)["critic_result"]
    assert captured["timeout"] == 300
    assert (critic["is_valid"], critic["passed"], critic["not_evaluated"],
            critic["evaluation_status"]) == (None, None, True, "timeout_or_error")


def test_legacy_critic_invalid_json_is_not_silent_valid(monkeypatch, gen):
    _prepare_critic(monkeypatch, gen, lambda *a, **kw: {"success": True, "content": "bad"})
    critic = _run_critic(gen)["critic_result"]
    assert (critic["is_valid"], critic["passed"], critic["not_evaluated"],
            critic["evaluation_status"]) == (None, None, True, "invalid_response")


def test_quality_candidate_skips_paragraph_polish_before_gateway(monkeypatch, gen):
    def fail_polish(*args, **kwargs):
        raise AssertionError("candidate must not run detached paragraph rewrite")
    monkeypatch.setattr(gen, "_ghc_rewrite_paragraphs", fail_polish)
    result = gen._ghc_inspect_quality(1, "候选正文", {"_quality_candidate_draft": True}, "", "沈砚秋", "")
    quality = result["quality_result"]
    assert result["content"] == "候选正文"
    assert (quality["evaluation_status"], quality["passed"], quality["not_evaluated"]) == (
        "deferred_to_quality_gateway", None, True)


def test_paragraph_rewrite_has_bounded_output_and_timeout(monkeypatch, gen):
    import core.config as config_mod
    captured = {}
    revised_text = "修订后的完整段落，保留事实并删去重复解释。"
    def fake_call(*args, **kwargs):
        captured.update(kwargs)
        return {"success": True, "content": revised_text}
    monkeypatch.setattr(config_mod, "call_ollama_safe", fake_call)
    monkeypatch.setattr(gen, "_ghc_char_secret_hint", lambda lore: "")
    revised = gen._ghc_rewrite_one_para({"suggestion": "减少解释"}, "原段落" * 10, "", "沈砚秋", "")
    assert revised == revised_text
    assert (captured["timeout"], captured["max_tokens"], captured["options"]["num_predict"]) == (
        300, 4096, 4096)
