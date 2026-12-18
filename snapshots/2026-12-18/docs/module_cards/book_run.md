# 模块卡 · core/book_run

> 源: `core/book_run.py` · 1497 行 · 卡生成于 mtime 1797502051
> 职责: BookRun：整批写作的持久化目标、唯一调度与失败收尾。

## 入口符号（行号定位用，禁止整读源码）
- class `BookRunStore` L98
- class `BookRunRunner` L643
- def `_now` L69
- def `_parse_time` L73
- def `_new_run_id` L82
- def `_positive_int` L86

## 调用方（谁 import 它）
- ai_controller_helpers
- ai_controller_writing_entry_mixin
- book_run_export

## 它依赖的 core 模块
- audit_freshness
- book_run_acceptance_evidence
- book_run_errors
- book_run_formal_outcome
- book_run_recovery_support
- book_run_report_render
- book_run_settled_evidence
- book_run_stop_fence
- book_run_validation
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_run.py
- tests/test_book_run_acceptance_evidence.py
- tests/test_book_run_adapter.py
- tests/test_book_run_body_evidence.py
- tests/test_book_run_control_heartbeat.py
