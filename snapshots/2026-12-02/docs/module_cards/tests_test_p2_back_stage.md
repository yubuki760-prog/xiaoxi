# 模块卡 · core/tests.test_p2_back_stage

> 源: `core/tests/test_p2_back_stage.py` · 270 行 · 卡生成于 mtime 1791751474
> 职责: P2 后段修复回归：设定总账单轨化 / project_state 双轨收口+只增不改 /

## 入口符号（行号定位用，禁止整读源码）
- class `_BoomContent` L179
- def `test_setting_ledger_single_track_read_priority` L27
- def `test_setting_card_manager_writes_single_track` L62
- def `test_project_state_authoritative_path_and_archive` L93
- def `test_project_state_dual_track_paths_and_legacy_load` L120
- def `test_chapter_text_authoritative_name_guard` L156
- def `test_reconciliation_exception_not_reported_pass` L187
- def `test_chunked_skip_trace_and_summary` L213
- def `test_output_versioning_same_size_content_change` L256

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- ai_controller
- chapter_generator
- chunked_generation_engine
- output_versioning
- project_state_manager
- reconciliation_engine
- setting_card_manager
- setting_ledger_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_doubao_healing_snapshot_checks_phantom.py
- tests/test_extreme_boundary_stress.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_historical_regression_mutex_matrix.py
