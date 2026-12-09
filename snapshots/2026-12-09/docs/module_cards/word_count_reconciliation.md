# 模块卡 · core/word_count_reconciliation

> 源: `core/word_count_reconciliation.py` · 131 行 · 卡生成于 mtime 1796307403
> 职责: 需求漂移批3（问题7）：全书字数对账报告——只报告不动刀。

## 入口符号（行号定位用，禁止整读源码）
- def `_three_segment_message` L31
- def `build_reconciliation_report` L36
- def `collect_actual_words` L102
- def `save_reconciliation_report` L124

## 调用方（谁 import 它）
- ai_controller_helpers
- book_export_service

## 它依赖的 core 模块
- project_layout

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_export_service.py
- tests/test_demand_fidelity_reconciliation.py
