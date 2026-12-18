# 模块卡 · core/book_run_adapter

> 源: `core/book_run_adapter.py` · 1219 行 · 卡生成于 mtime 1797530543
> 职责: BookRun 与真实写作链之间的应用适配器。

## 入口符号（行号定位用，禁止整读源码）
- class `ActiveChainBookAdapter` L52
- def `_book_quality_envelope` L40
- def `_human_review_status` L49

## 调用方（谁 import 它）
- ai_controller_helpers
- ai_controller_writing_entry_mixin

## 它依赖的 core 模块
- accepted_effect_keys
- book_final_audit
- book_run_accepted_outcome
- book_run_export
- book_run_generation_text
- book_run_s2_render
- book_run_word_reconciliation
- chapter_application_service
- chapter_generation_commit
- chapter_lifecycle

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac12_export_matrix.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_accepted_artifact_receipt_recovery.py
- tests/test_accepted_recovery_quality_and_memory.py
