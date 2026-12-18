# 模块卡 · core/book_run_status_review

> 源: `core/book_run_status_review.py` · 83 行 · 卡生成于 mtime 1797507643
> 职责: BookRun 最终报告的复核判定与持久化载荷（供 book_run_task_status 投影使用）。

## 入口符号（行号定位用，禁止整读源码）
- def `parse_report_timestamp` L18
- def `is_older_report` L30
- def `incomplete_review_reasons` L42
- def `needs_persist` L64
- def `projection_payload` L72

## 调用方（谁 import 它）
- book_run_task_status

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
