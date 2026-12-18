# 模块卡 · core/recovered_task_status_persistence

> 源: `core/recovered_task_status_persistence.py` · 102 行 · 卡生成于 mtime 1797158961
> 职责: 恢复任务时把 BookRun 状态投影经 TaskPlanner 落盘并回读确认。

## 入口符号（行号定位用，禁止整读源码）
- def `_bind_planner_project` L9
- def `_status_was_saved` L24
- def `_update_projection_metadata` L35
- def `apply_book_run_status_during_recovery` L44
- def `persist_recovered_task_status` L71

## 调用方（谁 import 它）
- ai_controller_recovery_support

## 它依赖的 core 模块
- book_run_task_status

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
