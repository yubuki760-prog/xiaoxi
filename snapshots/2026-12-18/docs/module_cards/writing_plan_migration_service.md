# 模块卡 · core/writing_plan_migration_service

> 源: `core/writing_plan_migration_service.py` · 45 行 · 卡生成于 mtime 1796627403
> 职责: 项目服务的计划迁移门面：执行迁移并把报告登记到 workspace。

## 入口符号（行号定位用，禁止整读源码）
- def `migrate_for_project_service` L7
- def `migrate_command` L26
- def `migration_message` L39

## 调用方（谁 import 它）
- writing_command_service
- writing_project_service

## 它依赖的 core 模块
- writing_plan_migration

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_plan_migration_workspace.py
