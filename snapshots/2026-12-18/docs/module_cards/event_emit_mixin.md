# 模块卡 · core/event_emit_mixin

> 源: `core/event_emit_mixin.py` · 640 行 · 卡生成于 mtime 1796971829
> 职责: 公共事件发布子系统 V2 —— 消除 15+ 模块中的 _emit_event 重复代码，提供完整事件能力。

## 入口符号（行号定位用，禁止整读源码）
- class `EventRecord` L41
- class `EventFilterRule` L53
- class `InterceptorRecord` L69
- class `EventEmitMixin` L85
- class `EventBatchProcessor` L498
- class `EventPriorityQueue` L565

## 调用方（谁 import 它）
- chapter_writing_planner
- experience_distiller
- outline_manager
- self_evolution_engine
- setting_card_manager
- setting_relationship_engine
- unified_capability_bus
- user_demand_parser
- world_state_manager

## 它依赖的 core 模块
- enhanced_event_bus
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_event_emit_mixin_safety.py
