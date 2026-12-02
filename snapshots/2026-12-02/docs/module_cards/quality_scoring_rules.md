# 模块卡 · core/quality_scoring_rules

> 源: `core/quality_scoring_rules.py` · 1460 行 · 卡生成于 mtime 1792219480
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_try_load_dynamic_worldview` L335
- def `_apply_dynamic_worldview_to_dimensions` L372
- def `_build_worldview_scoring_baseline` L409
- def `get_dynamic_dimensions` L456
- def `_gdd_collect_all_tags` L502
- def `_gdd_match_genre_modifiers` L515
- def `_gdd_dynamic_genre_fallback` L526
- def `_gdd_apply_genre_weights` L547
- def `_gdd_shift_weights` L561
- def `_gdd_apply_pacing_adjustment` L570
- def `_gdd_normalize_weights` L593
- def `_gdd_apply_worldview` L607
- def `_adjust_weights_by_history` L633
- def `_load_poison_rules_for_quality_check` L666
- def `render_scoring_prompt` L723
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- quality_inspector

## 它依赖的 core 模块
- configurable_parameters
- dynamic_genre_adapter
- dynamic_narrative_profile
- dynamic_worldview_engine
- paths
- project_layout
- research_knowledge_bridge
- safe_exceptions
- setting_card_manager
- setting_ledger_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_cross_step_compatibility_matrix.py
