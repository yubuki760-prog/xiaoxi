# 模块卡 · core/word_count_reconciliation

> 源: `core/word_count_reconciliation.py` · 193 行 · 卡生成于 mtime 1796917778
> 职责: 需求漂移批3（问题7）：全书字数对账报告——只报告不动刀。

## 入口符号（行号定位用，禁止整读源码）
- class `CollectedWords` L32
- def `_three_segment_message` L45
- def `_incomplete_report` L50
- def `_deviation_band` L75
- def `_unavailable_target_report` L85
- def `_safe_count` L103
- def `_chapter_gaps` L115
- def `build_reconciliation_report` L122
- def `collect_actual_words` L158
- def `save_reconciliation_report` L186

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
- tests/test_legacy_word_count_reconciliation.py
