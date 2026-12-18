# 模块卡 · core/reader_engagement_simulator

> 源: `core/reader_engagement_simulator.py` · 2641 行 · 卡生成于 mtime 1797436376
> 职责: 读者沉浸模拟器（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `ReaderEngagementSimulator` L570
- def `_curve_statistics` L343
- def `_curve_monotony` L351
- def `_deduplicate_strings` L373
- def `_confusion_reasons` L383
- def `_resolved_mystery_ratio` L398
- def `_paragraph_type` L411
- def `_paragraph_tone` L424
- def `_paragraph_flags` L434
- def `_hook_paragraphs` L461
- def `_is_chapter_heading` L468
- def `_body_paragraphs` L477
- def `_opening_excerpt` L485
- def `_closing_excerpt` L502
- def `_quality_label` L518
- def `_opening_improvement_hints` L528
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_writing_planner
- quality_dimension_scoring_mixin

## 它依赖的 core 模块
- event_bus
- reader_engagement_constants
- reader_engagement_estimation_mixin
- reader_engagement_models
- reader_engagement_text_helpers
- safe_exceptions
- text_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_reader_engagement_hook_contract.py
- tests/test_reader_engagement_input_resilience.py
