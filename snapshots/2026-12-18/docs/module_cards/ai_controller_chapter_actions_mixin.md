# 模块卡 · core/ai_controller_chapter_actions_mixin

> 源: `core/ai_controller_chapter_actions_mixin.py` · 522 行 · 卡生成于 mtime 1797511427
> 职责: AIController 章节生成/修订/评估/导出动作处理器 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `AIChapterActionHandlerMixin` L63
- def `_chapter_eval_read_body_resilient` L42

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- ai_controller_chapter_actions_support
- ai_controller_chapter_support
- audit_freshness
- book_export_service
- book_final_audit
- chapter_authorization_gate
- chapter_range_policy
- chapter_state_store
- config
- intent_schema

## 读取的配置键
- `HEALTH_CHECK_INTERVAL_CHAPTERS`
- `SILENT_HEALTH_CHECK`

## 相关测试
- tests/test_batch_writing_authorization_entry.py
- tests/test_chapter_intent_params_integrity.py
- tests/test_chapter_range_explicit_input.py
- tests/test_chapter_rewrite_intent_scope.py
- tests/test_full_audit_failure_and_freshness.py
