# 模块卡 · core/progress_missing_task_recovery

> 源: `core/progress_missing_task_recovery.py` · 45 行 · 卡生成于 mtime 1797347662
> 职责: ProgressTracker 缺失任务记录的 accepted 成功恢复与完成态同步。

## 入口符号（行号定位用，禁止整读源码）
- def `ensure_accepted_progress_record` L10
- def `finalize_completed_progress` L29

## 调用方（谁 import 它）
- ai_controller_helpers
- progress_tracker

## 它依赖的 core 模块
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_progress_completion_sync.py
