# 模块卡 · core/book_run_recovery_support

> 源: `core/book_run_recovery_support.py` · 96 行 · 卡生成于 mtime 1797435078
> 职责: BookRun accepted 恢复与质检快照的纯数据辅助。

## 入口符号（行号定位用，禁止整读源码）
- def `_failure_error_type` L18
- def `hard_blocked_failed_record` L24
- def `accepted_recovery_generation` L37
- def `quality_report_current_hash` L56
- def `restored_quality_scores` L66
- def `commit_display_payload` L83

## 调用方（谁 import 它）
- book_run

## 它依赖的 core 模块
- chapter_state_store
- quality_context_assembler

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_run_body_evidence.py
