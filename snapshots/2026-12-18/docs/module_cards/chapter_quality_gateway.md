# 模块卡 · core/chapter_quality_gateway

> 源: `core/chapter_quality_gateway.py` · 486 行 · 卡生成于 mtime 1797534631
> 职责: 统一章节质量网关：生成、处置、定向反馈与最佳候选。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterQualityGateway` L47
- def `_resolve_opening_rewrite_budget` L27

## 调用方（谁 import 它）
- ai_controller_helpers
- arc_chapter_rewrite
- book_run_adapter
- chapter_application_service
- revision_quality_reevaluation

## 它依赖的 core 模块
- authoring_meta_quarantine
- chapter_continuity_context
- chapter_prose_view
- chapter_quality_decision
- chapter_quality_gateway_rewrite
- chapter_retry_candidate
- chapter_rewrite_guide_feedback
- fallback_trace
- granular_revision_engine
- outline_reconciliation_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_adjacent_chapter_continuity.py
- tests/test_arc_quality_gate_regressions.py
- tests/test_authoring_meta_runtime_guards.py
- tests/test_book_run_adapter.py
- tests/test_chapter_application_service.py
