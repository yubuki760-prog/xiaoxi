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
- ai_controller
- chapter_generator
- chapter_persistence_subscriber
- coherence_audit_scheduler
- core_fortress
- hotkey_manager
- intent_analyzer
- module_integrity_governance_engine
- …共 27 个

## 它依赖的 core 模块
- unified_logger

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_plot_arc_flexibility.py
- tests/test_runtime_guard_selftest.py
