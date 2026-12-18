# 模块卡 · core/demand_application_service

> 源: `core/demand_application_service.py` · 281 行 · 卡生成于 mtime 1797248553
> 职责: 组合需求应用服务：顺序执行、依赖阻断、消息幂等与效果对账。

## 入口符号（行号定位用，禁止整读源码）
- class `DemandApplicationService` L12

## 调用方（谁 import 它）
- ai_controller_demand_helpers

## 它依赖的 core 模块
- chapter_state_store
- demand_action_store
- plan_manifest

## 读取的配置键
- （无）

## 相关测试
- tests/test_combined_demand_failure_status.py
- tests/test_demand_action_idempotency.py
- tests/test_demand_real_cas_conflict.py
