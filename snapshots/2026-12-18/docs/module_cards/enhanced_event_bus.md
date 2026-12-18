# 模块卡 · core/enhanced_event_bus

> 源: `core/enhanced_event_bus.py` · 2424 行 · 卡生成于 mtime 1797085098
> 职责: 增强事件总线（V1.39.01）。

## 入口符号（行号定位用，禁止整读源码）
- class `EventPriority` L103
- class `Event` L118
- class `DeliveryResult` L156
- class `EventLog` L183
- class `DeadLetterEntry` L247
- class `Subscription` L307
- class `EventAggregator` L363
- class `EnhancedEventBus` L486
- def `get_enhanced_event_bus` L2362
- def `subscribe_chapter_generated` L2400
- def `extract_chapter_event` L2407
- def `reset_enhanced_event_bus` L2414

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_helpers
- ai_self_upgrade_engine
- chapter_accepted_effects
- conflict_arc_tracker
- emotional_arc_engine
- event_emit_mixin
- evolution_coordinator
- foreshadowing_payoff_manager
- freeform_task_planner
- …共 22 个

## 它依赖的 core 模块
- callback_utils
- paths
- wal_rotation_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_ai_controller_arc_routing.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_event_bus_unification.py
- tests/test_event_bus_wal_json.py
