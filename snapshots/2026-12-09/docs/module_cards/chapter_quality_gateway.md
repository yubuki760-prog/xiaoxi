# 模块卡 · core/chapter_quality_gateway

> 源: `core/chapter_quality_gateway.py` · 590 行 · 卡生成于 mtime 1796826405
> 职责: 统一章节质量网关：生成、处置、定向反馈与最佳候选。

## 入口符号（行号定位用，禁止整读源码）
- class `QualityDecision` L23
- class `ChapterQualityGateway` L195
- def `_quality_score` L48
- def `_retry_threshold` L65
- def `_apply_legacy_failed_signal` L77
- def `_quality_status` L92
- def `_apply_mechanical_acceptance` L104
- def `_finalize_quality_action` L111
- def `evaluate_chapter_quality` L128
- def `_apply_coverage_disposition` L181

## 调用方（谁 import 它）
- ai_controller_helpers
- arc_chapter_rewrite
- book_run_adapter
- chapter_application_service
- revision_quality_reevaluation

## 它依赖的 core 模块
- ai_controller_helpers
- chapter_retry_candidate
- config
- fallback_trace
- granular_revision_engine
- quality_coverage
- quality_dimension_registry
- quality_fallback
- quality_feedback_builder
- quality_mechanical_acceptance

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_rewrite_loop.py
- tests/test_book_run_adapter.py
- tests/test_chapter_application_service.py
- tests/test_chapter_mechanical_acceptance.py
- tests/test_chapter_text_audit.py
