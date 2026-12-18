# 模块卡 · core/book_run_word_reconciliation

> 源: `core/book_run_word_reconciliation.py` · 130 行 · 卡生成于 mtime 1797157968
> 职责: BookRun 报告正文的独立字数对账；只统计，不删改或补写正文。

## 入口符号（行号定位用，禁止整读源码）
- def `_as_dict` L15
- def `load_project_word_target` L19
- def `_read_chapter_text` L41
- def `_chapter_prose_words` L61
- def `_chapter_word_totals` L77
- def `_aggregate_words` L86
- def `reconcile_report_words` L109

## 调用方（谁 import 它）
- book_run_adapter
- book_run_task_status

## 它依赖的 core 模块
- chapter_prose_view

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
