# 模块卡 · core/fallback_trace

> 源: `core/fallback_trace.py` · 97 行 · 卡生成于 mtime 1792075966
> 职责: 🌟 治理专项⑥·面 B：静默兜底留痕唯一入口（回退必留痕的汇点）。

## 入口符号（行号定位用，禁止整读源码）
- class `FallbackTriggeredError` L44
- class `NetworkAccessBlockedError` L48
- def `note_quiet_fallback` L57
- def `_emit` L86
- def `get_fallback_stats` L95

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
- …共 45 个

## 它依赖的 core 模块
- unified_logger

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_call_model_options_bridge.py
- tests/test_plot_arc_flexibility.py
- tests/test_runtime_guard_selftest.py
- tests/test_sixpiece_project_dir.py
