# 模块卡 · core/fallback_trace

> 源: `core/fallback_trace.py` · 101 行 · 卡生成于 mtime 1796840470
> 职责: 🌟 治理专项⑥·面 B：静默兜底留痕唯一入口（回退必留痕的汇点）。

## 入口符号（行号定位用，禁止整读源码）
- class `FallbackTriggeredError` L45
- class `NetworkAccessBlockedError` L49
- def `note_quiet_fallback` L59
- def `_emit` L89
- def `get_fallback_stats` L98

## 调用方（谁 import 它）
- __init__
- action_executor
- ai_controller_chapter_support
- ai_controller_event_governance_mixin
- ai_controller_helpers
- ai_controller_history_state_mixin
- ai_controller_history_state_support
- ai_controller_intent_state_mixin
- ai_controller_outline_actions_mixin
- ai_controller_outline_support
- …共 49 个

## 它依赖的 core 模块
- unified_logger

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_call_model_options_bridge.py
- tests/test_chapter_lifecycle.py
- tests/test_legacy_fallback_trace.py
- tests/test_plot_arc_flexibility.py
