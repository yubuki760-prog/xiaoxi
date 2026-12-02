# 模块卡 · core/cross_module_coordinator

> 源: `core/cross_module_coordinator.py` · 1783 行 · 卡生成于 mtime 1792300910
> 职责: 跨模块事件协调器 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `ModuleStatus` L67
- class `WorkflowStatus` L78
- class `EventAggregationMode` L91
- class `EventHandlerInfo` L105
- class `ModuleState` L120
- class `WorkflowStep` L143
- class `WorkflowDefinition` L161
- class `WorkflowExecutionResult` L177
- class `AggregatedEvent` L197
- class `CrossModuleCoordinator` L209
- def `get_cross_module_coordinator` L1728
- def `emit_cross_module_event` L1760
- def `update_module_status` L1769
- def `execute_workflow` L1778

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- event_bus
- log_compat
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_full_feature_implementation_matrix.py
