# 模块卡 · core/quality_scoring_rules

> 源: `core/quality_scoring_rules.py` · 1492 行 · 卡生成于 mtime 1797528902
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_try_load_dynamic_worldview` L235
- def `_apply_dynamic_worldview_to_dimensions` L272
- def `_build_worldview_scoring_baseline` L309
- def `get_dynamic_dimensions` L356
- def `_gdd_collect_all_tags` L399
- def `_gdd_match_genre_modifiers` L412
- def `_gdd_apply_genre_weights` L423
- def `_gdd_shift_weights` L437
- def `_gdd_apply_pacing_adjustment` L446
- def `_gdd_normalize_weights` L469
- def `_gdd_apply_worldview` L483
- def `_weak_dimension_names` L509
- def `_boost_and_normalize_weights` L520
- def `_adjust_weights_by_history` L533
- def `_load_poison_rules_for_quality_check` L547
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_support
- ai_controller_runtime_mixin
- quality_check_catalog
- quality_check_envelope
- quality_dimension_registry
- quality_inspector
- revision_quality_reevaluation

## 它依赖的 core 模块
- configurable_parameters
- dynamic_narrative_profile
- dynamic_worldview_engine
- narrative_pacing_analyzer
- paths
- project_layout
- quality_base_dimensions
- quality_coverage
- quality_dimension_aliases
- quality_dimension_score

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_quarantine.py
- tests/test_cross_step_compatibility_matrix.py
- tests/test_genre_soften_p4.py
- tests/test_import_cycles.py
- tests/test_opening_gate_weight.py
