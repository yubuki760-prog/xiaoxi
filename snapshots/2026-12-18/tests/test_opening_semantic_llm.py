"""LLM 真语义层 · 模块级行为测试（TDD 红相，2026-10-07）。

锁定 core/opening_semantic_llm.py 三职责（设计规格：
docs/superpowers/specs/2026-10-07-opening-semantic-llm-layer-design.md）：
1. build_semantic_prompt   —— prompt 构造（正文截前 6000 字、7 维定义、上下文字段）
2. validate_semantic_output —— 输出契约校验（7 维齐全数值、越界 clamp、三列表字符串）
3. run_semantic_llm_scoring —— llm_utils.llm_call 封装，失败只返回 (None, reason)

降级留痕单点原则：本模块严禁调用 note_quiet_fallback（留痕统一在 opening_scorer）。
本文件所有失败路径用例均不带 allow_quiet_fallback 豁免标记——
兜底监工会在模块偷偷留痕时直接判失败，即"单点原则"的活体锁定。
"""
from typing import Any, cast

import pytest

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


# =============================================================================
#  1. build_semantic_prompt
# =============================================================================
def test_prompt_includes_seven_dimensions():
    p = oslm.build_semantic_prompt(**_ctx())
    for key in oslm.SEMANTIC_DIMENSION_KEYS:
        assert key in p, f"prompt 缺维度定义: {key}"


def test_prompt_includes_context_fields():
    p = oslm.build_semantic_prompt(**_ctx())
    assert "1" in p
    assert "300" in p          # 章号/总章数
    assert "玄幻" in p                        # genre_tags
    assert "主角觉醒血脉" in p                # 章纲
    assert "hooks" not in p                  # 不得泄漏内部英文维名以外的噪音(基本健全性)


def test_prompt_serializes_structured_chapter_outline_without_losing_fields():
    outline = {
        "title": "第1章 雨夜线索",
        "summary": "主角在雨夜核查旧案",
        "key_scenes": ["发现血迹", "接到警告"],
    }
    prompt = oslm.build_semantic_prompt(**_ctx(chapter_outline=outline))

    assert "雨夜核查旧案" in prompt
    assert "key_scenes" in prompt
    assert "发现血迹" in prompt
    assert "接到警告" in prompt


def test_prompt_truncates_content_to_6000_chars():
    p = oslm.build_semantic_prompt(**_ctx(content="字" * 9000))
    assert "字" * 6001 not in p, "正文未截断到 6000 字"
    assert "字" * 6000 in p, "正文截断位置不对（应保留前 6000 字）"


# =============================================================================
#  2. validate_semantic_output
# =============================================================================
def test_validate_accepts_valid_payload():
    ok, normalized, reason = oslm.validate_semantic_output(dict(VALID_PAYLOAD))
    assert ok is True, f"合法契约被判非法: {reason}"
    assert normalized is not None
    assert normalized["scores"]["hook_strength"] == 78
    assert normalized["issues"] == ["开头钩子稍弱"]
    assert normalized["confidence"] == 0.6


def test_validate_rejects_missing_dimension():
    bad = cast(Any, dict(VALID_PAYLOAD))
    scores = cast(dict[str, int], VALID_PAYLOAD["scores"])
    bad["scores"] = {k: v for k, v in scores.items() if k != "genre_fit"}
    ok, normalized, reason = oslm.validate_semantic_output(bad)
    assert ok is False
    assert normalized is None
    assert "genre_fit" in reason


def test_validate_rejects_non_numeric_score():
    scores = cast(dict[str, int], VALID_PAYLOAD["scores"])
    bad = cast(Any, dict(VALID_PAYLOAD))
    bad["scores"] = dict(scores, hook_strength="很高")
    ok, normalized, reason = oslm.validate_semantic_output(bad)
    assert ok is False
    assert normalized is None
    assert reason, "拒绝时必须给出原因"


def test_validate_clamps_out_of_range_scores():
    scores = cast(dict[str, int], VALID_PAYLOAD["scores"])
    edge = cast(Any, dict(VALID_PAYLOAD))
    edge["scores"] = dict(scores, hook_strength=150, genre_fit=-5)
    ok, normalized, reason = oslm.validate_semantic_output(edge)
    assert ok is True, f"越界分应 clamp 放行而非降级: {reason}"
    assert normalized is not None
    assert normalized["scores"]["hook_strength"] == 100
    assert normalized["scores"]["genre_fit"] == 0


def test_validate_rejects_non_string_list_items():
    bad = dict(VALID_PAYLOAD)
    bad["suggestions"] = [{"text": "前200字抛出冲突"}]
    ok, normalized, reason = oslm.validate_semantic_output(bad)
    assert ok is False
    assert normalized is None
    assert reason


def test_validate_defaults_missing_confidence():
    slim = dict(VALID_PAYLOAD)
    slim.pop("confidence")
    ok, normalized, _ = oslm.validate_semantic_output(slim)
    assert ok is True
    assert normalized is not None
    assert normalized["confidence"] == 0.5


# =============================================================================
#  3. run_semantic_llm_scoring
# =============================================================================
def test_run_returns_payload_and_uses_llm_call_contract(monkeypatch):
    captured = {}

    def fake_llm_call(user_prompt, system_prompt="", **kw):
        captured["user_prompt"] = user_prompt
        captured["system_prompt"] = system_prompt
        captured["kw"] = kw
        return dict(VALID_PAYLOAD)

    monkeypatch.setattr(oslm, "llm_call", fake_llm_call)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert reason == ""
    assert payload is not None
    assert payload["scores"]["hook_strength"] == 78
    assert captured["kw"].get("enforce_json") is True
    assert captured["kw"].get("temperature") == pytest.approx(0.2)
    assert captured["kw"].get("max_tokens") == 1200
    assert captured["kw"].get("timeout") == 180
    assert str(oslm.SEMANTIC_PROMPT_TRUNCATE) in captured["user_prompt"], "prompt 应声明正文截断字数"


def test_run_exception_returns_reason_without_fallback_trace(monkeypatch):
    def boom(*a, **kw):
        message = "LLM 通道超时"
        raise RuntimeError(message)

    monkeypatch.setattr(oslm, "llm_call", boom)
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert payload is None
    assert reason
    assert "LLM 通道超时" in reason


def test_run_non_dict_output_returns_reason(monkeypatch):
    monkeypatch.setattr(oslm, "llm_call", lambda *a, **kw: "这不是 JSON 对象")
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert payload is None
    assert reason


def test_run_invalid_contract_returns_reason(monkeypatch):
    monkeypatch.setattr(oslm, "llm_call", lambda *a, **kw: {"scores": {"hook_strength": 80}})
    payload, reason = oslm.run_semantic_llm_scoring(**_ctx())
    assert payload is None
    assert reason


# =============================================================================
#  4. score_opening 集成（三层校验之第三层分流，开关 SEMANTIC_LLM_LAYER_ENABLED）
# =============================================================================
_LONG_CONTENT = "少年立于山巅，剑光如虹，他握紧了拳头，知道今日之战在所难免。" * 25


def _score_with_llm(monkeypatch, llm_payload=None, llm_exc=None, enabled=True, **score_kw):
    calls = []

    def fake_llm_call(user_prompt, system_prompt="", **kw):
        calls.append(kw)
        if llm_exc is not None:
            raise llm_exc
        return llm_payload

    monkeypatch.setattr(oslm, "llm_call", fake_llm_call)
    monkeypatch.setattr(osc, "SEMANTIC_LLM_LAYER_ENABLED", enabled)
    result = osc.OpeningScorer().score_opening(
        content=score_kw.pop("content", _LONG_CONTENT),
        chapter_num=score_kw.pop("chapter_num", 1),
        volume_num=score_kw.pop("volume_num", 1),
        genre_tags=score_kw.pop("genre_tags", ["玄幻"]),
        total_chapters=score_kw.pop("total_chapters", 300),
        chapter_outline=score_kw.pop("chapter_outline", "主角觉醒血脉，初遇宿敌"),
    )
    return result, calls


def _expected_dims(llm_scores):
    return {
        dim: round(llm_scores[dim] / 100.0 * weight)
        for dim, weight in osc.OPENING_SCORE_WEIGHTS.items()
    }


def _assert_full_ai_result(result) -> None:
    assert result["check_method"] == "full_ai"
    assert result["semantic_layer"] == "llm"
    scores = cast(dict[str, int], VALID_PAYLOAD["scores"])
    assert result["dimensions"] == _expected_dims(scores)
    assert "开头钩子稍弱" in result["issues"], "LLM issues 必须并入"
    extra = [i for i in result["issues"] if i != "开头钩子稍弱"]
    assert all("偏差" in i for i in extra), "除交叉校验标注外不得混入其他来源 issues"
    assert result["suggestions"] == ["前200字抛出核心冲突"]
    assert result["red_flags"] == ["LLM红旗：开篇定位混乱"], "LLM 给出 red_flags 时必须直接采用"


def test_score_opening_llm_takeover_full_ai(monkeypatch):
    payload = dict(VALID_PAYLOAD)
    payload["red_flags"] = ["LLM红旗：开篇定位混乱"]
    result, calls = _score_with_llm(monkeypatch, llm_payload=payload)
    assert calls, "开关开启时必须调用 LLM"
    _assert_full_ai_result(result)


def test_score_opening_dict_outline_reaches_llm_without_crashing(monkeypatch):
    outline = {"summary": "主角在雨夜核查旧案", "key_events": ["发现血迹"]}
    result, calls = _score_with_llm(
        monkeypatch, llm_payload=dict(VALID_PAYLOAD), chapter_outline=outline
    )

    assert calls, "结构化章纲不得在 Prompt 构造阶段中断语义评分"
    assert result["check_method"] == "full_ai"
    assert result["semantic_layer"] == "llm"


def test_score_opening_full_ai_total_uses_weighted_recompute(monkeypatch):
    result, _ = _score_with_llm(monkeypatch, llm_payload=dict(VALID_PAYLOAD))
    expected_dims = _expected_dims(VALID_PAYLOAD["scores"])
    assert result["total_score"] == sum(expected_dims.values())
    assert result["dimensions"] == expected_dims
    assert result["grade"] == "good", "76 分应按阈值表落 good"
    assert result["red_flags"] == [], "LLM red_flags 为空时回填规则层检测"


@pytest.mark.allow_quiet_fallback(reason="测试目标即降级留痕路径:LLM 调用异常时 opening_scorer 必须 note_quiet_fallback 显式留痕")
def test_score_opening_llm_exception_degrades_with_fallback_trace(monkeypatch):
    result, calls = _score_with_llm(
        monkeypatch, llm_exc=RuntimeError("LLM 通道超时")
    )
    assert calls, "降级前必须先尝试调用 LLM"
    assert result["check_method"] == "rule_based"
    assert result["semantic_layer"] == "approx"
    assert result["issues"], "降级必须注入标注"
    assert result["issues"][0].startswith("⚠️ LLM 真语义层降级")
    assert "LLM 通道超时" in result["issues"][0], "降级标注必须带原因"


@pytest.mark.allow_quiet_fallback(reason="测试目标即降级留痕路径:契约非法输出必须降级并 note_quiet_fallback 留痕")
def test_score_opening_invalid_llm_output_degrades(monkeypatch):
    result, _ = _score_with_llm(
        monkeypatch, llm_payload={"scores": {"hook_strength": 80}}
    )
    assert result["semantic_layer"] == "approx"
    assert result["check_method"] == "rule_based"
    assert result["issues"][0].startswith("⚠️ LLM 真语义层降级")


@pytest.mark.allow_quiet_fallback(reason="测试语义层超时后的诚实降级留痕")
def test_semantic_timeout_is_unevaluated_and_not_confirmed_severe_redflag(monkeypatch):
    result, _ = _score_with_llm(monkeypatch, llm_exc=RuntimeError("wall-clock 超时"))
    assert result["semantic_layer"] == "approx"
    assert result["semantic_evaluation_status"] == "unavailable"
    assert result["not_evaluated"] == ["opening_semantic"]
    assert result["red_flags"] == []
    assert not any("读者认知严重缺失" in flag for flag in result["red_flags"])


def test_opening_merge_accepts_legacy_boolean_not_evaluated():
    from core.quality_result_merger import _promote_opening_special_result

    inspection = {"not_evaluated": False}
    result = {"not_evaluated": ["opening_semantic"], "special_score": 68}
    _promote_opening_special_result("opening_quality", result, inspection)
    assert inspection["not_evaluated"] == [
        {"check": "opening_semantic", "reason": "检查未完成"},
    ]
    assert inspection["special_score"] == 68


def test_score_opening_switch_off_never_calls_llm(monkeypatch):
    result, calls = _score_with_llm(
        monkeypatch, llm_payload=dict(VALID_PAYLOAD), enabled=False
    )
    assert calls == [], "开关关闭时严禁调用 LLM"
    assert result["semantic_layer"] == "disabled"
    assert result["check_method"] == "rule_based", "开关关闭须与现行行为完全一致"


def test_score_opening_cross_check_annotations(monkeypatch):
    low = cast(Any, dict(VALID_PAYLOAD))
    low["scores"] = dict.fromkeys(cast(dict[str, int], VALID_PAYLOAD["scores"]), 0)
    low["issues"] = []
    result, _ = _score_with_llm(monkeypatch, llm_payload=low)
    deviations = [i for i in result["issues"] if "语义层与规则层偏差" in i]
    assert deviations, "LLM 分与前两层偏差超阈值必须标注（只标注不改分）"
    assert any("维度" in d for d in deviations)
    assert result["total_score"] == 0, "交叉校验只标注不改分"


def test_score_opening_short_content_guard_skips_llm(monkeypatch):
    result, calls = _score_with_llm(
        monkeypatch, llm_payload=dict(VALID_PAYLOAD), content="太短"
    )
    assert calls == [], "<300 字前置守卫不得调用 LLM"
    assert result["total_score"] == 40
    assert result["is_exception"] is True
    assert result["semantic_layer"] == "disabled"
