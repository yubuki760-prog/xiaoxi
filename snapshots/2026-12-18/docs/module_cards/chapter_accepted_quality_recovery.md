# 模块卡 · core/chapter_accepted_quality_recovery

> 源: `core/chapter_accepted_quality_recovery.py` · 155 行 · 卡生成于 mtime 1797342936
> 职责: 中断重写后，从同 accepted hash 的快照或质量事件恢复评分。

## 入口符号（行号定位用，禁止整读源码）
- def `_snapshot_from_run_start` L17
- def `_snapshot_from_quality_event` L25
- def `accepted_quality_snapshot` L42
- def `_restore_score` L49
- def `_restore_disposition` L55
- def `_restore_issue_codes` L61
- def `_apply_quality_snapshot` L67
- def `restore_accepted_quality` L74
- def `run_started_quality_snapshot` L92
- def `_nonaccepted_early_result` L102
- def `recovery_early_result` L115
- def `projections_current` L127
- def `recover_legacy` L143

## 调用方（谁 import 它）
- chapter_state_store

## 它依赖的 core 模块
- chapter_lifecycle
- safe_io

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
