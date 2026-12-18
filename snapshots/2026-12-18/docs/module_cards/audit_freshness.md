# 模块卡 · core/audit_freshness

> 源: `core/audit_freshness.py` · 192 行 · 卡生成于 mtime 1797331049
> 职责: 终审报告与当前章节 hash 的新鲜度核对；不重跑终审、不改写旧报告。

## 入口符号（行号定位用，禁止整读源码）
- def `_stale_reason` L13
- def `_freshness_status` L26
- def `audit_report_freshness` L35
- def `current_chapter_versions` L59
- def `book_run_quality_freshness` L82
- def `_stored_report_hash` L117
- def `_current_chapter_hash` L123
- def `_chapter_quality_status` L136
- def `refresh_audit_freshness` L159

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- book_run

## 它依赖的 core 模块
- book_audit_chapter_loader
- chapter_lifecycle
- chapter_state_store
- path_utils
- project_layout

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_audit_chapter_loader.py
- tests/test_book_run_quality_freshness.py
- tests/test_full_audit_failure_and_freshness.py
