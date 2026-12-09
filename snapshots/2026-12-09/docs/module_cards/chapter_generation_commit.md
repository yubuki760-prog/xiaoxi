# 模块卡 · core/chapter_generation_commit

> 源: `core/chapter_generation_commit.py` · 383 行 · 卡生成于 mtime 1796717095
> 职责: 短批次/弧路径与 BookRun 共用的章节 accepted 提交适配（Task 6）。

## 入口符号（行号定位用，禁止整读源码）
- def `commit_generated_chapter` L16
- def `_replay_early_result` L84
- def `_operation_identity` L105
- def `_attempt_hash_set` L117
- def `_start_candidate` L123
- def `_preflight_state` L133
- def `_replay_accepted_effect_key` L148
- def `_accepted_replay` L159
- def `_existing_effect_replay` L187
- def `_start_error_type` L204
- def `_write_candidate` L208
- def `_quality_values` L219
- def `_commit_and_project` L232
- def `_mark_projection_degraded` L278
- def `_projection_failure_result` L294
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_helpers
- book_run_adapter
- chapter_application_service

## 它依赖的 core 模块
- chapter_effect_contract
- chapter_lifecycle
- chapter_state_store
- project_layout
- projection_rebuilders
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
- tests/test_book_run_adapter.py
