# 模块卡 · core/reader_engagement_simulator

> 源: `core/reader_engagement_simulator.py` · 2612 行 · 卡生成于 mtime 1796635577
> 职责: 读者沉浸模拟器（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `ReaderEngagementSimulator` L550
- def `_curve_statistics` L341
- def `_curve_monotony` L349
- def `_deduplicate_strings` L371
- def `_confusion_reasons` L381
- def `_resolved_mystery_ratio` L396
- def `_paragraph_type` L409
- def `_paragraph_tone` L422
- def `_paragraph_flags` L432
- def `_hook_paragraphs` L459
- def `_opening_excerpt` L466
- def `_closing_excerpt` L482
- def `_quality_label` L498
- def `_opening_improvement_hints` L508
- def `_closing_improvement_hints` L529
- def `get_reader_engagement_simulator` L2533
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
- （无，新增功能须补）
