# 模块卡 · core/outline_application_service

> 源: `core/outline_application_service.py` · 853 行 · 卡生成于 mtime 1797444850
> 职责: 大纲确认、待办恢复与状态修复应用服务（Task12 第一切片）。

## 入口符号（行号定位用，禁止整读源码）
- class `OutlinePorts` L38
- class `OutlineApplicationService` L63

## 调用方（谁 import 它）
- ai_controller_outline_support
- ai_controller_patch
- task_executor

## 它依赖的 core 模块
- authoritative_path_engine
- enhanced_event_bus
- outline_confirmation_guard
- outline_generation_flow_support
- outline_recovery_project_scope
- outline_task_selection
- safe_exceptions
- safe_utils
- writing_authorization

## 读取的配置键
- `ENABLE_OUTLINE_GENERATION`

## 相关测试
- tests/test_architecture_contract.py
- tests/test_extended_import_cycles.py
- tests/test_outline_application_input_resilience.py
- tests/test_outline_application_service.py
- tests/test_outline_confirmation_quality_gate.py
