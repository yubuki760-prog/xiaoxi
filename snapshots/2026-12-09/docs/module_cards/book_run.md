# 模块卡 · core/book_run

> 源: `core/book_run.py` · 1458 行 · 卡生成于 mtime 1796721841
> 职责: BookRun：整批写作的持久化目标、唯一调度与失败收尾。

## 入口符号（行号定位用，禁止整读源码）
- class `BookRunError` L56
- class `BookRunNotFoundError` L60
- class `BookRunStorageError` L64
- class `BookRunConflictError` L68
- class `BookRunLeaseError` L72
- class `BookRunStore` L105
- class `BookRunRunner` L626
- def `_now` L76
- def `_parse_time` L80
- def `_new_run_id` L89
- def `_positive_int` L93
- def `_render_report_chapters` L1385
- def `_render_report_finalization` L1404
- def `render_report_markdown` L1418

## 调用方（谁 import 它）
- ai_controller_helpers
- ai_controller_writing_entry_mixin
- book_run_export

## 它依赖的 core 模块
- audit_freshness
- safe_io
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_run.py
- tests/test_book_run_adapter.py
- tests/test_book_run_control_heartbeat.py
- tests/test_book_run_e2e.py
- tests/test_book_run_entry.py
