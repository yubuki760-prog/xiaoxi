# -*- coding: utf-8 -*-
"""评分 prompt 输出约束强化 + 多层字符串化 JSON 解包 · 红相（2026-10-08 观测实锤）。

真实 probe 观测（verify3_raw_probe.py）：llm_call 信封 success=True 但
CONTENT_TYPE=str、CONTENT_HEAD 空——模型在 Ollama JSON mode 下输出
JSON 字符串标量/空串（合法 JSON 但非对象），契约正确拒绝降级。

本轮修法（模型/prompt 层，最小干预）：
1. 系统 prompt 明确硬约束：必须输出 JSON 对象本身、禁止字符串包裹、禁止空响应
2. 用户 prompt 输出契约段加"必须以 { 开头"硬约束 + 正确示例（few-shot 锚定形态）
3. run_semantic_llm_scoring 字符串解包升级为多层（最多 3 层）：
   双层/三层字符串化 JSON（模型二次编码）必须解出，纯文本仍拒绝

失败路径用例不带 allow_quiet_fallback——run_semantic_llm_scoring 严禁留痕（规则6）。
"""
import json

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


# ---------------------------------------------------------------------------
#  1. 系统 prompt 硬约束
# ---------------------------------------------------------------------------
def test_system_prompt_requires_object_itself():
    """系统 prompt 必须声明"输出 JSON 对象本身"（不是字符串/评语）。"""
    assert "必须输出 JSON 对象本身" in oslm._SYSTEM_PROMPT


def test_system_prompt_forbids_string_wrapped_output():
    """模型实锤输出字符串标量——prompt 必须显式禁止把 JSON 包在字符串里。"""
    assert "禁止把 JSON 包在字符串里" in oslm._SYSTEM_PROMPT


def test_system_prompt_forbids_empty_output():
    """模型实锤输出空串——prompt 必须显式禁止空响应。"""
    assert "禁止输出空响应" in oslm._SYSTEM_PROMPT


# ---------------------------------------------------------------------------
#  2. 用户 prompt 契约段强化
# ---------------------------------------------------------------------------
def test_user_prompt_requires_brace_start():
    """输出契约段必须有"必须以 { 开头"锚定对象字面量形态。"""
    prompt = oslm.build_semantic_prompt("正文内容")
    assert "必须以 { 开头" in prompt


def test_user_prompt_contains_strict_example():
    """必须带正确示例（few-shot），含具体数值锚定 scores/confidence 形态。"""
    prompt = oslm.build_semantic_prompt("正文内容")
    assert "正确示例" in prompt
    assert '"confidence": 0.9' in prompt


# ---------------------------------------------------------------------------
#  3. 多层字符串化 JSON 解包（行为）
# ---------------------------------------------------------------------------
def test_run_unwraps_multilevel_stringified_json(monkeypatch):
    """双层/三层字符串化 JSON（模型二次编码）必须解出对象，不得降级。"""
    inner = json.dumps(VALID_PAYLOAD, ensure_ascii=False)      # 单层（既有支持）
    double = json.dumps(inner, ensure_ascii=False)             # 双层（红相目标）
    triple = json.dumps(double, ensure_ascii=False)            # 三层（红相目标）
    for label, wrapped in (("单层", inner), ("双层", double), ("三层", triple)):
        def fake(user_prompt, system_prompt="", **kw):
            return {"success": True, "content": wrapped, "error": ""}

        monkeypatch.setattr(oslm, "llm_call", fake)
        payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
        assert payload is not None, f"{label}字符串化 JSON 必须解出对象，实际拒绝: {reason}"
        assert isinstance(payload.get("scores"), dict)


def test_plain_text_still_rejected_after_multilevel_unwrap(monkeypatch):
    """多层解包强化后纯文本仍必须拒绝（不许把评语臆造成分数）。"""
    def fake(user_prompt, system_prompt="", **kw):
        return {"success": True, "content": "开头整体不错，节奏还行", "error": ""}

    monkeypatch.setattr(oslm, "llm_call", fake)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert payload is None
    assert "非 JSON" in reason
