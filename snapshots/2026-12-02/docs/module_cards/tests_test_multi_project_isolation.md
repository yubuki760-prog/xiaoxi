# 模块卡 · core/tests.test_multi_project_isolation

> 源: `core/tests/test_multi_project_isolation.py` · 531 行 · 卡生成于 mtime 1791905228
> 职责: 多工程隔离性 + 断点续接 综合测试。

## 入口符号（行号定位用，禁止整读源码）
- def `_make_ppm` L22
- def `_make_sub` L27
- def `test_ppm_singleton_per_project` L32
- def `test_chapter_persistence_no_crosstalk` L56
- def `test_project_state_no_crosstalk` L103
- def `test_task_plan_no_crosstalk` L139
- def `test_logs_no_crosstalk` L167
- def `test_state_dirty_no_crosstalk` L203
- def `test_reflections_no_crosstalk` L242
- def `test_event_bus_isolation_via_registration` L290
- def `test_breakpoint_resume` L343
- def `test_three_projects_simultaneous` L431
- def `test_subscriber_cache_key_normalization` L496
- def `_get_event_bus` L528

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_doubao_healing_snapshot_checks_phantom.py
- tests/test_extreme_boundary_stress.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_historical_regression_mutex_matrix.py
