# 模块卡 · core/book_export_planning

> 源: `core/book_export_planning.py` · 95 行 · 卡生成于 mtime 1797439750
> 职责: 导出时解析计划总章数；冲突或不可读来源只报告，不猜测完整性。

## 入口符号（行号定位用，禁止整读源码）
- def `_planned_total_from_source` L10
- def `_merge_planned_totals` L27
- def `load_planned_total` L37
- def `task_plan_totals_from_payload` L61
- def `planned_total_from_payload` L81

## 调用方（谁 import 它）
- book_export_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_export_plan_conflict.py
