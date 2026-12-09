# 模块卡 · core/recovery_control_application_service

> 源: `core/recovery_control_application_service.py` · 219 行 · 卡生成于 mtime 1796621443
> 职责: 任务恢复、续写范围、中断检查与健康门的统一查询/决策服务。

## 入口符号（行号定位用，禁止整读源码）
- class `RecoveryControlService` L15
- class `ControllerRecoveryPorts` L179
- def `recovery_service_for` L214

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_chapter_support
- ai_controller_runtime_mixin

## 它依赖的 core 模块
- project_layout
- safe_utils

## 读取的配置键
- `HEALTH_CHECK_INTERVAL_CHAPTERS`

## 相关测试
- tests/test_architecture_contract.py
- tests/test_recovery_control_application_service.py
