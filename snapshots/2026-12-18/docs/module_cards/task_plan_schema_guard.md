# 模块卡 · core/task_plan_schema_guard

> 源: `core/task_plan_schema_guard.py` · 60 行 · 卡生成于 mtime 1797414887
> 职责: 任务计划恢复前的字段类型守卫；只拒绝显式畸形值，不补写历史缺省。

## 入口符号（行号定位用，禁止整读源码）
- def `_valid_number` L20
- def `_numeric_error` L30
- def `_container_error` L40
- def `plan_validation_error` L49

## 调用方（谁 import 它）
- task_planner

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_task_plan_schema_guard.py
