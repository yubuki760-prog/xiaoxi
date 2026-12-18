# 模块卡 · core/writing_plan_migration

> 源: `core/writing_plan_migration.py` · 234 行 · 卡生成于 mtime 1797143140
> 职责: 旧全局任务计划的可回溯、幂等迁移。

## 入口符号（行号定位用，禁止整读源码）
- class `PlanMigrationService` L34
- def `_sha256` L22
- def `_read_plan` L26

## 调用方（谁 import 它）
- writing_plan_migration_service

## 它依赖的 core 模块
- atomic_write
- writing_project_repair

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
- tests/test_writing_accessibility.py
- tests/test_writing_plan_migration_workspace.py
- tests/test_writing_project_binding_migration.py
- tests/test_writing_project_service.py
