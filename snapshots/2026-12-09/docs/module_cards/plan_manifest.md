# 模块卡 · core/plan_manifest

> 源: `core/plan_manifest.py` · 247 行 · 卡生成于 mtime 1796382522
> 职责: 计划数值 manifest：当前 revision、来源、CAS 与可重建投影。

## 入口符号（行号定位用，禁止整读源码）
- class `RevisionConflictError` L23
- class `PlanManifestStore` L37

## 调用方（谁 import 它）
- ai_controller_demand_helpers
- book_export_service
- demand_application_service
- plan_revision_service
- plot_flow_session
- project_creation_service
- task_planner

## 它依赖的 core 模块
- safe_io
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_action_idempotency.py
- tests/test_demand_real_cas_conflict.py
- tests/test_demand_route_fidelity.py
- tests/test_plan_manifest_store.py
- tests/test_plan_revision_service.py
