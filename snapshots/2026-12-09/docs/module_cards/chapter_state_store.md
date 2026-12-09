# 模块卡 · core/chapter_state_store

> 源: `core/chapter_state_store.py` · 743 行 · 卡生成于 mtime 1796722178
> 职责: 章节状态仓库：CAS、fencing 租约、不可变候选与可恢复正文投影。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterStoreError` L28
- class `StateUnavailableError` L32
- class `LeaseHeldError` L36
- class `ExternalModificationError` L40
- class `ProjectionWriteError` L50
- class `CandidateNotFoundError` L54
- class `EffectConflictError` L58
- class `CheckedState` L63
- class `ChapterStateStore` L73
- def `_now` L69

## 调用方（谁 import 它）
- ai_controller_helpers
- audit_freshness
- book_export_service
- book_run_adapter
- book_run_recovery_support
- chapter_application_service
- chapter_generation_commit
- chapter_persistence_subscriber
- chapter_prompt_assembly_mixin
- context_builder
- …共 24 个

## 它依赖的 core 模块
- chapter_effect_contract
- chapter_lifecycle
- path_utils
- project_layout
- projection_receipts
- safe_io
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
- tests/test_book_export_service.py
