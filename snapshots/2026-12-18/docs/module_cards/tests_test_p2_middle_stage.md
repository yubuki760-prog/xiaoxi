# 模块卡 · core/tests.test_p2_middle_stage

> 源: `core/tests/test_p2_middle_stage.py` · 338 行 · 卡生成于 mtime 1797249911
> 职责: P2 中段（大纲→分卷→章纲→任务规划）缺陷修复回归测试。

## 入口符号（行号定位用，禁止整读源码）
- def `_core_import` L24
- def `test_chapter_writing_planner_idempotent_guard` L35
- def `test_chapter_writing_planner_multi_project_isolation` L77
- def `test_chapter_writing_planner_foreshadow_scope` L111
- def `test_task_planner_plans_dir_per_project` L144
- def `test_unified_outline_pipeline_multi_project_isolation` L171
- def `test_plot_progression_engine_persistence_dir_isolation` L207
- def `_make_analysis` L244
- def `test_story_driven_start_chapter_offset` L255
- def `test_story_driven_template_branch_substring` L270
- def `test_outline_manager_truncation_log_and_shift_guard` L300
- def `test_hierarchical_clean_batch_audit_logs` L329

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- foreshadowing_payoff_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_accepted_chapter_replay_guard.py
- tests/test_accepted_quality_reopen.py
- tests/test_ac_trace.py
- tests/test_adjacent_chapter_continuity.py
