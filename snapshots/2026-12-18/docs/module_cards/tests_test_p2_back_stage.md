# 模块卡 · core/tests.test_p2_back_stage

> 源: `core/tests/test_p2_back_stage.py` · 378 行 · 卡生成于 mtime 1796654024
> 职责: P2 后段修复回归：设定总账单轨化 / project_state 双轨收口+只增不改 /

## 入口符号（行号定位用，禁止整读源码）
- class `_BoomContent` L202
- def `test_setting_ledger_single_track_read_priority` L29
- def `test_setting_card_manager_writes_single_track` L64
- def `test_project_state_authoritative_path_and_archive` L95
- def `test_project_state_dual_track_paths_and_legacy_load` L122
- def `test_chapter_text_authoritative_name_guard` L158
- def `test_reconciliation_exception_not_reported_pass` L210
- def `test_chunked_skip_trace_and_summary` L236
- def `test_output_versioning_same_size_content_change` L279
- def `test_sequence_counter_corruption_does_not_overwrite_versions` L296
- def `test_sequence_ids_remain_contiguous` L312
- def `test_output_read_io_failure_is_not_silent` L323
- def `test_cleanup_reports_delete_failure` L341
- def `test_invalid_metadata_shape_does_not_abort_version_list` L367

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- ai_controller
- chapter_generator
- chunked_generation_engine
- output_versioning
- project_layout
- project_state_manager
- reconciliation_engine
- setting_card_manager
- setting_ledger_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_accepted_chapter_replay_guard.py
- tests/test_accepted_quality_reopen.py
- tests/test_ac_trace.py
- tests/test_adjacent_chapter_continuity.py
