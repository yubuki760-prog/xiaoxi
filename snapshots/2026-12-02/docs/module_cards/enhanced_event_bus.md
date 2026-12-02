# 模块卡 · core/enhanced_event_bus

> 源: `core/enhanced_event_bus.py` · 2421 行 · 卡生成于 mtime 1796042585
> 职责: 增强事件总线（V1.39.01）。

## 入口符号（行号定位用，禁止整读源码）
- class `EventPriority` L102
- class `Event` L117
- class `DeliveryResult` L155
- class `EventLog` L182
- class `DeadLetterEntry` L246
- class `Subscription` L306
- class `EventAggregator` L362
- class `EnhancedEventBus` L485
- def `get_enhanced_event_bus` L2359
- def `subscribe_chapter_generated` L2397
- def `extract_chapter_event` L2404
- def `reset_enhanced_event_bus` L2411

## 调用方（谁 import 它）
- ai_controller
- ai_controller_helpers
- ai_self_upgrade_engine
- conflict_arc_tracker
- emotional_arc_engine
- event_emit_mixin
- foreshadowing_payoff_manager
- freeform_task_planner
- narrative_pacing_analyzer
- patch_receiver
- …共 16 个

## 它依赖的 core 模块
- callback_utils
- event_bus_bridge
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_ai_controller_arc_routing.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_event_bus_unification.py
- tests/test_extreme_boundary_stress.py
