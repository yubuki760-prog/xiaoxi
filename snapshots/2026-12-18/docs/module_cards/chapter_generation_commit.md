# 模块卡 · core/chapter_generation_commit

> 源: `core/chapter_generation_commit.py` · 396 行 · 卡生成于 mtime 1797338539
> 职责: 短批次/弧路径与 BookRun 共用的章节 accepted 提交适配（Task 6）。

## 入口符号（行号定位用，禁止整读源码）
- def `arc_rejected_result` L19
- def `commit_generated_chapter` L33
- def `_replay_early_result` L107
- def `_operation_identity` L128
- def `_attempt_hash_set` L140
- def `_start_candidate` L146
- def `_preflight_state` L156
- def `_replay_accepted_effect_key` L171
- def `_accepted_replay` L182
- def `_existing_effect_replay` L210
- def `_start_error_type` L227
- def `_write_candidate` L231
- def `_quality_values` L242
- def `_commit_and_project` L255
- def `_mark_projection_degraded` L301
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_helpers
- arc_chapter_rewrite
- arc_rejected_commit_support
- book_run_adapter
- chapter_application_service

## 它依赖的 core 模块
- chapter_commit_lease_support
- chapter_effect_contract
- chapter_lifecycle
- chapter_state_store
- project_layout
- projection_rebuilders
- rejected_candidate_store
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_projection_exception_recovery.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
