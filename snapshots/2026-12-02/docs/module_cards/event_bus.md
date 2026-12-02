# 模块卡 · core/event_bus

> 源: `core/event_bus.py` · 889 行 · 卡生成于 mtime 1792340361
> 职责: 事件总线 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `_ClassOrInstanceMethod` L84
- class `EventPriority` L120
- class `EventType` L129
- class `Event` L180
- class `EventBus` L232
- def `_resolve_event_bus` L64
- def `get_event_bus` L803
- def `global_event_bus` L856
- def `publish_event` L864
- def `subscribe_event` L879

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
- …共 19 个

## 它依赖的 core 模块
- event_bus_bridge
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_event_bus_unification.py
- tests/test_p1_ghost_imports.py
- core/tests/test_multi_project_isolation.py
