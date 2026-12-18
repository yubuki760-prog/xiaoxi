# 模块卡 · core/chapter_state_store

> 源: `core/chapter_state_store.py` · 713 行 · 卡生成于 mtime 1797531965
> 职责: 章节状态仓库：CAS、fencing 租约、不可变候选与可恢复正文投影。

## 入口符号（行号定位用，禁止整读源码）
- class `StateUnavailableError` L36
- class `LeaseHeldError` L40
- class `ProjectionWriteError` L44
- class `CandidateNotFoundError` L48
- class `EffectConflictError` L52
- class `CheckedState` L57
- class `ChapterStateStore` L64

## 调用方（谁 import 它）
- accepted_compensation
- ai_controller_chapter_actions_mixin
- ai_controller_helpers
- audit_freshness
- book_audit_chapter_loader
- book_export_service
- book_run_acceptance_evidence
- book_run_adapter
- book_run_recovery_support
- chapter_accepted_effects
- …共 43 个

## 它依赖的 core 模块
- chapter_accepted_quality_recovery
- chapter_effect_contract
- chapter_interrupted_state_recovery
- chapter_lifecycle
- chapter_projection_receipt
- chapter_quality_receipt
- chapter_state_domain_events
- chapter_state_errors
- chapter_state_input_support
- chapter_state_recovery_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_projection_exception_recovery.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
