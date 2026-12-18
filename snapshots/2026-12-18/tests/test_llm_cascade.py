"""core/llm_cascade.py 单元测试（纯逻辑，零真实 LLM 调用）。

覆盖：
- LLMQualityLevel 属性（quality_percent / order / can_degrade / next_level）
- LLMDegradationStep / LLMCascadeResult 属性
- LLMCascadeExecutor 注册 / 逐级降级 / 全失败 / 未注册级别跳过 / max_levels 截断 / 异常兜底 / 统计
- create_llm_cascade 便捷工厂
- safe_llm_call 单次调用 + 降级兜底
全部执行函数用 lambda / 普通函数 mock，不触达任何真实模型。
"""

import pytest

from core.llm_cascade import (
    DegradationTrigger,
    LLMCascadeExecutor,
    LLMCascadeResult,
    LLMDegradationStep,
    LLMQualityLevel,
    create_llm_cascade,
    safe_llm_call,
)

# ---------------------------------------------------------------------------
# 1. LLMQualityLevel
# ---------------------------------------------------------------------------

def test_quality_level_percent_and_order():
    assert LLMQualityLevel.FULL.quality_percent == 100.0
    assert LLMQualityLevel.COMPACT.quality_percent == 85.0
    assert LLMQualityLevel.STRUCTURED.quality_percent == 60.0
    assert LLMQualityLevel.RULE_BASED.quality_percent == 40.0
    assert LLMQualityLevel.OFFLINE.quality_percent == 25.0
    assert LLMQualityLevel.FAILED.quality_percent == 0.0

    assert [lvl.order for lvl in LLMQualityLevel] == [0, 1, 2, 3, 4, 5]


def test_quality_level_next_level_chain():
    assert LLMQualityLevel.FULL.next_level() is LLMQualityLevel.COMPACT
    assert LLMQualityLevel.COMPACT.next_level() is LLMQualityLevel.STRUCTURED
    assert LLMQualityLevel.STRUCTURED.next_level() is LLMQualityLevel.RULE_BASED
    assert LLMQualityLevel.RULE_BASED.next_level() is LLMQualityLevel.OFFLINE
    assert LLMQualityLevel.OFFLINE.next_level() is LLMQualityLevel.FAILED
    # 已在最低级时保持不变（不越界）
    assert LLMQualityLevel.FAILED.next_level() is LLMQualityLevel.FAILED


def test_quality_level_can_degrade():
    for lvl in LLMQualityLevel:
        assert lvl.can_degrade() is (lvl is not LLMQualityLevel.FAILED)


# ---------------------------------------------------------------------------
# 2. 数据类属性
# ---------------------------------------------------------------------------

def test_degradation_step_is_usable():
    assert LLMDegradationStep(level=LLMQualityLevel.FULL, success=True).is_usable is True
    assert LLMDegradationStep(level=LLMQualityLevel.COMPACT, success=True).is_usable is True
    # 失败不可用
    assert LLMDegradationStep(level=LLMQualityLevel.FULL, success=False).is_usable is False
    # FAILED 即使标记成功也不可用
    assert LLMDegradationStep(level=LLMQualityLevel.FAILED, success=True).is_usable is False


def test_cascade_result_properties():
    r = LLMCascadeResult()
    assert r.levels_tried == 0
    assert r.was_degraded is False
    assert r.degradation_amount == 100.0  # 失败时按 100 计算

    ok = LLMCascadeResult(
        success=True,
        final_level=LLMQualityLevel.COMPACT,
        quality_estimate=85.0,
        steps_tried=[LLMDegradationStep(level=LLMQualityLevel.FULL)],
    )
    assert ok.levels_tried == 1
    assert ok.was_degraded is True
    assert ok.degradation_amount == pytest.approx(15.0)
    assert "compact" in ok.summary()

    full = LLMCascadeResult(success=True, final_level=LLMQualityLevel.FULL,
                            quality_estimate=100.0)
    assert full.was_degraded is False
    assert full.degradation_amount == pytest.approx(0.0)

    failed = LLMCascadeResult(success=False, error_summary="boom")
    assert "失败" in failed.summary()
    assert "boom" in failed.summary()


# ---------------------------------------------------------------------------
# 3. LLMCascadeExecutor
# ---------------------------------------------------------------------------

def _fail(_data, _ctx):
    return None, "timeout"


def test_full_level_success():
    ex = LLMCascadeExecutor("t_full", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, lambda d, c: ("ok", None))

    result = ex.execute_cascade("payload")

    assert result.success is True
    assert result.final_level is LLMQualityLevel.FULL
    assert result.result == "ok"
    assert result.quality_estimate == pytest.approx(100.0)
    assert result.was_degraded is False
    assert result.levels_tried == 1
    assert result.steps_tried[0].duration_ms >= 0.0


def test_degrade_to_compact_on_full_failure():
    ex = LLMCascadeExecutor("t_compact", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, _fail)
    ex.register_level(LLMQualityLevel.COMPACT, lambda d, c: ("compact-ok", None))

    result = ex.execute_cascade()

    assert result.success is True
    assert result.final_level is LLMQualityLevel.COMPACT
    assert result.was_degraded is True
    assert result.quality_estimate == pytest.approx(85.0)
    assert result.levels_tried == 2
    # 第一级失败触发原因从错误文本识别
    assert result.steps_tried[0].success is False
    assert result.steps_tried[0].trigger is DegradationTrigger.TIMEOUT
    assert result.steps_tried[1].success is True


def test_all_levels_fail():
    ex = LLMCascadeExecutor("t_fail", track_degradation=False)
    for lvl in (LLMQualityLevel.FULL, LLMQualityLevel.COMPACT):
        ex.register_level(lvl, lambda d, c, _m="json parse error": (None, _m))

    result = ex.execute_cascade()

    assert result.success is False
    assert result.final_level is LLMQualityLevel.FAILED
    assert result.quality_estimate == 0.0
    assert result.levels_tried == 2
    assert result.error_summary == "json parse error"
    assert result.was_degraded is False


def test_unregistered_levels_are_skipped():
    ex = LLMCascadeExecutor("t_skip", track_degradation=False)
    ex.register_level(LLMQualityLevel.STRUCTURED, lambda d, c: ("struct-ok", None))

    result = ex.execute_cascade()

    assert result.success is True
    assert result.final_level is LLMQualityLevel.STRUCTURED
    assert result.levels_tried == 1


def test_max_levels_limits_attempts():
    ex = LLMCascadeExecutor("t_limit", max_levels=2, track_degradation=False)
    for lvl in (LLMQualityLevel.FULL, LLMQualityLevel.COMPACT,
                LLMQualityLevel.STRUCTURED, LLMQualityLevel.RULE_BASED):
        ex.register_level(lvl, _fail)

    result = ex.execute_cascade()

    assert result.success is False
    assert result.levels_tried == 2  # 只尝试前 2 级


def test_start_level_string_and_position():
    ex = LLMCascadeExecutor("t_start", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, lambda d, c: ("full", None))
    ex.register_level(LLMQualityLevel.RULE_BASED, lambda d, c: ("rule", None))

    result = ex.execute_cascade(start_level="rule_based")

    assert result.success is True
    assert result.final_level is LLMQualityLevel.RULE_BASED
    assert result.result == "rule"
    assert result.levels_tried == 1  # FULL 在起始级别之前，不会被尝试


def test_unregistered_unknown_start_level_falls_back_to_first():
    ex = LLMCascadeExecutor("t_unknown_start", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, lambda d, c: ("full", None))

    # 传入 Enum 之外的伪级别：index 查找失败 → 从第一级开始
    result = ex.execute_cascade(start_level=LLMQualityLevel.FAILED)

    # FAILED 不在 _level_order 中，start_idx 回退为 0 → 命中 FULL
    assert result.success is True
    assert result.final_level is LLMQualityLevel.FULL


@pytest.mark.parametrize("start_level", ["not_a_level", 7, object()])
def test_invalid_start_level_falls_back_to_full(start_level):
    ex = LLMCascadeExecutor("t_bad_start", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, lambda d, c: ("full", None))

    result = ex.execute_cascade(start_level=start_level)

    assert result.success is True
    assert result.final_level is LLMQualityLevel.FULL


@pytest.mark.parametrize("max_levels", ["bad", None, 0, -3])
def test_invalid_or_non_positive_max_levels_never_negative_slices(max_levels):
    ex = LLMCascadeExecutor("t_bad_max", max_levels=2, track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, _fail)
    ex.register_level(LLMQualityLevel.COMPACT, lambda d, c: ("compact", None))

    result = ex.execute_cascade(max_levels=max_levels)

    if max_levels == 0 or max_levels == -3:
        assert result.levels_tried == 0
        assert result.success is False
    else:
        assert result.levels_tried == 2
        assert result.success is True


def test_invalid_constructor_max_levels_uses_safe_default():
    ex = LLMCascadeExecutor("t_bad_default", max_levels="bad", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, lambda d, c: ("full", None))

    result = ex.execute_cascade()

    assert result.success is True
    assert result.final_level is LLMQualityLevel.FULL


def test_non_string_error_message_does_not_abort_cascade():
    ex = LLMCascadeExecutor("t_bad_error", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, lambda d, c: (None, {"reason": "timeout"}))
    ex.register_level(LLMQualityLevel.COMPACT, lambda d, c: ("compact", None))

    result = ex.execute_cascade()

    assert result.success is True
    assert result.final_level is LLMQualityLevel.COMPACT
    assert "timeout" in result.steps_tried[0].error_message


def test_function_exception_is_caught_and_degraded():
    def _boom(_data, _ctx):
        raise RuntimeError("kaboom")

    ex = LLMCascadeExecutor("t_exc", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, _boom)
    ex.register_level(LLMQualityLevel.COMPACT, lambda d, c: ("survived", None))

    result = ex.execute_cascade()

    assert result.success is True
    assert result.final_level is LLMQualityLevel.COMPACT
    first = result.steps_tried[0]
    assert first.success is False
    assert first.trigger is DegradationTrigger.UNKNOWN
    assert "kaboom" in first.error_message


def test_register_level_accepts_string_and_has_level():
    ex = LLMCascadeExecutor("t_register", track_degradation=False)
    ex.register_level("offline", lambda d, c: ("offline", None))

    assert ex.has_level(LLMQualityLevel.OFFLINE) is True
    assert ex.has_level("offline") is True
    assert ex.has_level("not_a_level") is False
    assert ex.has_level(LLMQualityLevel.FULL) is False


def test_execute_passes_data_and_context():
    captured = {}

    def _fn(data, ctx):
        captured["data"] = data
        captured["ctx"] = ctx
        return ("done", None)

    ex = LLMCascadeExecutor("t_ctx", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, _fn)

    ex.execute_cascade(data={"k": 1}, context={"proj": "p"})

    assert captured == {"data": {"k": 1}, "ctx": {"proj": "p"}}


def test_get_stats_rates():
    ex = LLMCascadeExecutor("t_stats", track_degradation=False)
    ex.register_level(LLMQualityLevel.FULL, _fail)
    ex.register_level(LLMQualityLevel.COMPACT, lambda d, c: ("ok", None))
    ex.execute_cascade()

    stats = ex.get_stats()
    assert stats["total_calls"] == 1
    assert stats["total_success"] == 1
    assert stats["total_failures"] == 0
    assert stats["total_degraded"] == 1
    assert stats["success_rate"] == pytest.approx(100.0)
    assert stats["full_success_rate"] == pytest.approx(0.0)
    assert stats["degrade_rate"] == pytest.approx(100.0)
    assert stats["by_level_attempts"] == {"full": 1, "compact": 1}
    assert stats["by_level_success"] == {"compact": 1}


def test_get_stats_empty_executor():
    stats = LLMCascadeExecutor("t_empty", track_degradation=False).get_stats()
    assert stats["total_calls"] == 0
    assert stats["success_rate"] == 0.0
    assert stats["full_success_rate"] == 0.0
    assert stats["degrade_rate"] == 0.0


# ---------------------------------------------------------------------------
# 4. create_llm_cascade 工厂
# ---------------------------------------------------------------------------

def test_create_llm_cascade_registers_only_provided_funcs():
    ex = create_llm_cascade(
        "t_factory",
        full_func=lambda d, c: ("f", None),
        offline_func=lambda d, c: ("o", None),
        track_degradation=False,
    )

    assert isinstance(ex, LLMCascadeExecutor)
    assert ex.has_level(LLMQualityLevel.FULL) is True
    assert ex.has_level(LLMQualityLevel.OFFLINE) is True
    assert ex.has_level(LLMQualityLevel.COMPACT) is False
    assert ex.has_level(LLMQualityLevel.STRUCTURED) is False
    assert ex.has_level(LLMQualityLevel.RULE_BASED) is False


# ---------------------------------------------------------------------------
# 5. safe_llm_call
# ---------------------------------------------------------------------------

def test_safe_llm_call_full_success():
    result, degraded, quality = safe_llm_call(
        "t_safe_full", lambda: "primary-ok", data=None
    )

    assert result == "primary-ok"
    assert degraded is False
    assert quality == pytest.approx(100.0)


def test_safe_llm_call_uses_fallback_func():
    def _boom():
        raise RuntimeError("llm down")

    result, degraded, quality = safe_llm_call(
        "t_safe_fb_func", _boom, fallback_func=lambda: "fallback-ok"
    )

    assert result == "fallback-ok"
    assert degraded is True
    assert quality == pytest.approx(25.0)  # OFFLINE 级别


def test_safe_llm_call_uses_fallback_value():
    def _boom():
        raise ValueError("bad format")

    result, degraded, quality = safe_llm_call(
        "t_safe_fb_value", _boom, fallback_value="const"
    )

    assert result == "const"
    assert degraded is True
    assert quality == pytest.approx(25.0)


def test_safe_llm_call_no_fallback_all_failed():
    def _boom():
        raise RuntimeError("nothing works")

    result, degraded, quality = safe_llm_call("t_safe_none", _boom)

    assert result is None
    assert degraded is True
    assert quality == pytest.approx(0.0)


def test_safe_llm_call_with_context_passes_args():
    seen = {}

    def _full(data, ctx):
        seen["data"], seen["ctx"] = data, ctx
        return "ctx-ok"

    result, degraded, _quality = safe_llm_call(
        "t_safe_ctx", _full, data={"a": 1}, context={"b": 2}
    )

    assert result == "ctx-ok"
    assert degraded is False
    assert seen == {"data": {"a": 1}, "ctx": {"b": 2}}
