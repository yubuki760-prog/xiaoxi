# 模块卡 · core/book_run_task_status

> 源: `core/book_run_task_status.py` · 207 行 · 卡生成于 mtime 1797507664
> 职责: BookRun 最终事实到任务计划状态的只读投影。

## 入口符号（行号定位用，禁止整读源码）
- def `_truthy` L40
- def `_as_dict` L44
- def `_completion_facts` L48
- def `_failed_run_status` L60
- def `_has_chapter_activity` L66
- def `_target_status` L70
- def `_project_target` L84
- def `delivery_facts` L112
- def `project_task_status` L124
- def `load_latest_book_run_report` L144
- def `_planned_chapter_count` L166
- def `_chapter_count_fields` L174
- def `apply_latest_book_run_status` L186

## 调用方（谁 import 它）
- book_run_export
- recovered_task_status_persistence

## 它依赖的 core 模块
- book_run_status_review
- book_run_word_reconciliation

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_run_task_status_projection.py
- tests/test_book_run_word_finalize_unified.py
- tests/test_recovery_book_run_status_persistence.py
