# 模块卡 · core/plan_revision_service

> 源: `core/plan_revision_service.py` · 176 行 · 卡生成于 mtime 1797499127
> 职责: 计划 revision 应用服务：创建、中途变更与投影刷新。

## 入口符号（行号定位用，禁止整读源码）
- class `PlanRevisionService` L18

## 调用方（谁 import 它）
- project_creation_service
- word_count_demand_consumption

## 它依赖的 core 模块
- plan_manifest
- plan_numeric_policy

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_real_cas_conflict.py
- tests/test_plan_revision_service.py
- tests/test_plan_revision_word_target_validation.py
- tests/test_project_creation_service.py
- tests/test_wizard_creation_flow.py
