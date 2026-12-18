# -*- coding: utf-8 -*-
"""llm_call 信封契约 · 红相（2026-10-08 线上验证 #3 实锤）。

真实 core.llm_utils.llm_call 返回信封 {"success","content",...}（call_ollama_json 契约，
消费方惯例见 outline_detail_filler.py:26-28 自查 success 并取 content），
而 opening_semantic_llm.run_semantic_llm_scoring 此前把信封当裸 payload 校验，
真语义层永远"缺少 scores 字典"降级（线上 semantic_layer 恒为 approx）。

本文件锁定：
1. 信封 success=True 必须拆 content 后校验（真实通道形态，绿相核心）
2. 信封 success=False 必须透传真实 error，不得误报"契约非法"
3. 裸 payload 直返保持兼容（历史 mock/直连形态）
4. 源码护栏：必须判 success、必须取 content
5. 集成：信封形态响应必须让 semantic_layer == "llm" 接管

失败路径用例均不带 allow_quiet_fallback 豁免——run_semantic_llm_scoring 严禁留痕
（降级留痕单点在 opening_scorer），兜底监工会在模块偷偷留痕时直接判失败。
"""
import inspect

import core.opening_scorer as osc
import core.opening_semantic_llm as oslm


VALID_PAYLOAD = {
    "scores": {
        "hook_strength": 78,
        "reader_cognition": 70,
        "structure_completeness": 82,
        "info_dump_control": 75,
        "no_middle_feeling": 80,
        "cliffhanger_quality": 68,
        "genre_fit": 72,
    },
    "issues": ["开头钩子稍弱"],
    "suggestions": ["前200字抛出核心冲突"],
    "red_flags": [],
    "confidence": 0.6,
}


def _ctx(**over):
    base = {
        "content": "少年立于山巅，剑光如虹。" * 20,
        "chapter_num": 1,
        "volume_num": 1,
        "genre_tags": ["玄幻", "热血"],
        "total_chapters": 300,
        "chapter_outline": "主角觉醒血脉，初遇宿敌",
    }
    base.update(over)
    return base


def test_run_unwraps_llm_call_envelope_success(monkeypatch):
    """真实 llm_call 返回 {success, content} 信封，必须拆封后校验。"""
    def fake(user_prompt, system_prompt="", **kw):
        return {"success": True, "content": dict(VALID_PAYLOAD), "error": ""}

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert reason == "", f"信封合法却被拒: {reason}"
    assert payload is not None
    assert payload["scores"]["hook_strength"] == 78


def test_run_envelope_failure_reports_real_error(monkeypatch):
    """success=False 信封必须透传真实错误，不得把调用失败误报为契约非法。"""
    def fake(user_prompt, system_prompt="", **kw):
        return {"success": False,
                "error": "Failed to extract a valid JSON object from Ollama response after 2 attempts."}

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert payload is None
    assert "Failed to extract" in reason, "必须透传 llm_call 真实错误"
    assert "缺少 scores" not in reason, "调用失败不得误报为契约非法"


def test_run_envelope_stringified_json_content(monkeypatch):
    """真实 LLM 信封 content 是字符串化 JSON（str），必须再拆一层后校验。"""
    import json

    def fake(user_prompt, system_prompt="", **kw):
        return {"success": True,
                "content": json.dumps(VALID_PAYLOAD, ensure_ascii=False),
                "error": ""}

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert reason == "", f"字符串化 JSON content 却被拒降级: {reason}"
    assert payload is not None
    assert payload["scores"]["hook_strength"] == 78
    src = inspect.getsource(oslm.run_semantic_llm_scoring)
    assert "json" in src and "load" in src, "必须对字符串化 JSON content 再拆一层"


def test_run_envelope_list_wrapped_content(monkeypatch):
    """真实 LLM 信封 content 是数组包裹对象（[{...}]），必须解出唯一 dict 元素。"""

    def fake(user_prompt, system_prompt="", **kw):
        return {"success": True, "content": [dict(VALID_PAYLOAD)], "error": ""}

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert reason == "", f"数组包裹对象却被拒降级: {reason}"
    assert payload is not None
    assert payload["scores"]["hook_strength"] == 78


def test_run_envelope_plain_text_content_rejected(monkeypatch):
    """content 是纯文本（非 JSON）时必须仍拒绝降级，不得放行。"""

    def fake(user_prompt, system_prompt="", **kw):
        return {"success": True, "content": "这是一段自然语言评语，不是 JSON。", "error": ""}

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert payload is None
    assert "非 JSON" in reason


def test_run_bare_payload_backcompat(monkeypatch):
    """历史形态（裸 payload 直返）保持可用。"""
    def fake(user_prompt, system_prompt="", **kw):
        return dict(VALID_PAYLOAD)

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert reason == "" and payload is not None


def test_run_source_unwraps_envelope():
    """源码护栏：run_semantic_llm_scoring 必须判 success 并取 content。"""
    src = inspect.getsource(oslm.run_semantic_llm_scoring)
    assert '"success"' in src, "必须判 llm_call 信封 success"
    assert '"content"' in src, "必须取信封 content 作为 payload"


def test_score_opening_envelope_takes_over_llm_layer(monkeypatch):
    """集成：信封形态 LLM 响应必须让真语义层接管（semantic_layer=='llm'）。"""
    def fake(user_prompt, system_prompt="", **kw):
        return {"success": True, "content": dict(VALID_PAYLOAD), "error": ""}

    monkeypatch.setattr(oslm, "llm_call", fake)
    monkeypatch.setattr(osc, "SEMANTIC_LLM_LAYER_ENABLED", True)
    res = osc.OpeningScorer().score_opening(
        content="少年立于山巅，剑光如虹。" * 25,
        chapter_num=1, volume_num=1,
        genre_tags=["玄幻"], total_chapters=300,
        chapter_outline="主角觉醒血脉，初遇宿敌",
    )
    assert res["semantic_layer"] == "llm", (
        f"信封响应应走 llm 层，实走 {res['semantic_layer']}，issues={res['issues'][:1]}"
    )
    assert res["check_method"] == "full_ai"
