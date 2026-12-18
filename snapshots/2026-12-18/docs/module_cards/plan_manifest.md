# 模块卡 · core/plan_manifest

> 源: `core/plan_manifest.py` · 284 行 · 卡生成于 mtime 1796996953
> 职责: 计划数值 manifest：当前 revision、来源、CAS 与可重建投影。

## 入口符号（行号定位用，禁止整读源码）
- class `RevisionConflictError` L49
- class `PlanManifestStore` L63
- def `_has_unsafe_task_id_characters` L24
- def `validate_task_id` L32

## 调用方（谁 import 它）
- ai_controller_demand_helpers
- book_export_service
- demand_application_service
- freeform_task_models
- freeform_task_planner
- outline_stub
- plan_revision_service
- plot_flow_session
- project_creation_service
- research_knowledge_bridge
- …共 12 个

## 它依赖的 core 模块
- safe_io
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_export_plan_conflict.py
- tests/test_demand_action_chat_routing.py
- tests/test_demand_action_idempotency.py
- tests/test_demand_real_cas_conflict.py
- tests/test_plan_manifest_store.py
