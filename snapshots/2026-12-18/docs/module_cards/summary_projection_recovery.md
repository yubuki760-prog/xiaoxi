# 模块卡 · core/summary_projection_recovery

> 源: `core/summary_projection_recovery.py` · 95 行 · 卡生成于 mtime 1797164246
> 职责: 从当前 accepted 版本的既有 chapter JSON 恢复摘要投影回执。

## 入口符号（行号定位用，禁止整读源码）
- def `_safe_summary_record` L13
- def `_pending_audit` L26
- def `_current_summary_artifact` L38
- def `audit_summary_receipt` L50
- def `recover_summary_receipt` L70

## 调用方（谁 import 它）
- memory_projection_rebuild
- projection_rebuilders

## 它依赖的 core 模块
- chapter_artifact_recovery
- chapter_state_store
- chapter_summary_evidence

## 读取的配置键
- （无）

## 相关测试
- tests/test_summary_projection_recovery.py
