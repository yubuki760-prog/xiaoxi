# 模块卡 · core/quality_scoring_rules

> 源: `core/quality_scoring_rules.py` · 1636 行 · 卡生成于 mtime 1796722333
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_try_load_dynamic_worldview` L387
- def `_apply_dynamic_worldview_to_dimensions` L424
- def `_build_worldview_scoring_baseline` L461
- def `get_dynamic_dimensions` L508
- def `_gdd_collect_all_tags` L551
- def `_gdd_match_genre_modifiers` L564
- def `_gdd_apply_genre_weights` L575
- def `_gdd_shift_weights` L589
- def `_gdd_apply_pacing_adjustment` L598
- def `_gdd_normalize_weights` L621
- def `_gdd_apply_worldview` L635
- def `_adjust_weights_by_history` L661
- def `_load_poison_rules_for_quality_check` L694
- def `render_scoring_prompt` L751
- def `_rsq_build_window_stats_text` L914
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_support
- ai_controller_runtime_mixin
- quality_check_catalog
- quality_dimension_registry
- quality_inspector

## 它依赖的 core 模块
- configurable_parameters
- dynamic_narrative_profile
- dynamic_worldview_engine
- narrative_pacing_analyzer
- paths
- project_layout
- quality_coverage
- quality_dimension_score
- research_knowledge_bridge
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_cross_step_compatibility_matrix.py
- tests/test_genre_soften_p4.py
- tests/test_opening_gate_weight.py
- tests/test_quality_check_catalog.py
- tests/test_quality_score_coverage.py
