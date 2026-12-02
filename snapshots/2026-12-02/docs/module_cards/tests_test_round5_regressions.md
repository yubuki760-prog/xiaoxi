# 模块卡 · core/tests.test_round5_regressions

> 源: `core/tests/test_round5_regressions.py` · 685 行 · 卡生成于 mtime 1792330446
> 职责: 第五轮缺陷修复回归测试。

## 入口符号（行号定位用，禁止整读源码）
- def `_make_ppm` L21
- def `test_atomic_write_no_tmp_leak_on_success` L26
- def `test_version_numbers_hardcoded` L61
- def `test_state_dirty_append_only` L111
- def `test_state_dirty_partial_success` L163
- def `test_state_dirty_legacy_format` L198
- def `test_chapter_persistence_updates_state` L236
- def `test_commit_failure_marks_dirty` L287
- def `test_thermal_log_suffix_is_jsonl` L321
- def `_assert_enforcer_empty_defense` L355
- def `test_setting_enforcer_check_violations_batch_contract` L361
- def `test_setting_enforcer_red_line_reads_all_conflicts_key` L389
- def `test_quality_inspector_setting_compliance_fail_close_on_bad_payload` L406
- def `test_outline_manager_has_explicit_value_sentinel` L419
- def `test_outline_constraint_packet_safety_lines_survive_truncation` L429
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- chapter_generator
- coherence_audit_scheduler
- outline_manager
- quality_inspector
- setting_constraint_enforcer
- setting_ledger_manager
- story_driven_outline_generator

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_doubao_healing_snapshot_checks_phantom.py
- tests/test_extreme_boundary_stress.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_historical_regression_mutex_matrix.py
