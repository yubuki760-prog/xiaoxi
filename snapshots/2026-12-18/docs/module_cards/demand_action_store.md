# 模块卡 · core/demand_action_store

> 源: `core/demand_action_store.py` · 290 行 · 卡生成于 mtime 1797351630
> 职责: 组合需求动作账本：ingress 幂等、稳定 action、attempt 与效果对账。

## 入口符号（行号定位用，禁止整读源码）
- class `IngressConflictError` L25
- class `DemandActionStore` L35
- def `_is_word_count_action` L20

## 调用方（谁 import 它）
- ai_controller_demand_helpers
- demand_application_service

## 它依赖的 core 模块
- safe_io
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_action_idempotency.py
- tests/test_demand_ledger_container_safety.py
- tests/test_demand_real_cas_conflict.py
- tests/test_demand_route_fidelity.py
