# 模块卡 · core/ai_controller_chapter_actions_mixin

> 源: `core/ai_controller_chapter_actions_mixin.py` · 473 行 · 卡生成于 mtime 1796621096
> 职责: AIController 章节生成/修订/评估/导出动作处理器 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `AIChapterActionHandlerMixin` L112
- def `_contains_any` L35
- def `_plan_batch_range` L40
- def `_outline_exists` L55
- def `_apply_resume_full_book_request` L63
- def `_apply_full_book_writing_defaults` L73
- def `_apply_batch_range` L87
- def `_chapter_evaluation_natural_language_route` L100

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- ai_controller_chapter_support
- audit_freshness
- book_export_service
- book_final_audit
- config
- recovery_control_application_service

## 读取的配置键
- `HEALTH_CHECK_INTERVAL_CHAPTERS`
- `SILENT_HEALTH_CHECK`

## 相关测试
- tests/test_recovery_control_application_service.py
- tests/test_task14_controller_final_audit.py
- tests/test_writing_controller_adapter.py
