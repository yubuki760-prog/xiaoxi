# 模块卡 · core/event_bus

> 源: `core/event_bus.py` · 947 行 · 卡生成于 mtime 1797428075
> 职责: 事件总线 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `_ClassOrInstanceMethod` L90
- class `EventPriority` L166
- class `EventType` L175
- class `Event` L226
- class `EventBus` L281
- def `_resolve_event_bus` L70
- def `_event_text` L126
- def `normalize_event_priority` L130
- def `_valid_event_type` L148
- def `_merge_event_data` L156
- def `get_event_bus` L861
- def `global_event_bus` L914
- def `publish_event` L922
- def `subscribe_event` L937

## 调用方（谁 import 它）
- __init__
- capability_registry
- character_relationship_graph
- character_voice_fingerprint
- cross_module_coordinator
- cross_novel_learning_system
- enhanced_narrative_engine
- freeform_task_planner
- gui_plugin_panel
- health_monitor
- …共 20 个

## 它依赖的 core 模块
- event_bus_bridge
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac6_quality_entry_parity.py
