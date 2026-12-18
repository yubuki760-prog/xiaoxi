# 模块卡 · core/state_manager

> 源: `core/state_manager.py` · 1306 行 · 卡生成于 mtime 1797487006
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `StateManager` L45
- def `_safe_task_id` L33
- def `_valid_state_payload` L41

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- outline_manager

## 它依赖的 core 模块
- authoritative_path_engine
- config
- log_compat
- paths
- project_state_manager
- safe_exceptions
- super_guardian

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_outline_confirmation_quality_gate.py
- tests/test_outline_empty_zombie_guard.py
- tests/test_psm_command_service.py
- tests/test_reconciliation_outline_confirmation.py
