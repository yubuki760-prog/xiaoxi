# 模块卡 · core/setting_constraint_enforcer

> 源: `core/setting_constraint_enforcer.py` · 549 行 · 卡生成于 mtime 1797134091
> 职责: 设定约束执行器（SettingConstraintEnforcer）。

## 入口符号（行号定位用，禁止整读源码）
- class `SettingConstraintEnforcer` L273
- def `_card_text` L45
- def `_split_sentences` L64
- def `_extract_hard_rules` L69
- def `_extract_numbers` L81
- def `_num_unit` L99
- def `_extract_time_lines` L104
- def `_card_aliases` L121
- def `_bilingual_names` L132
- def `_card_names` L140
- def `_parse_forbidden_terms` L149
- def `_forbidden_violations` L158
- def `_unique_units` L172
- def `_numeric_violations` L178
- def `_dedup_violations` L203
- def `_coverage_score` L214
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_support
- quality_dimension_scoring_mixin
- tests.test_round5_regressions

## 它依赖的 core 模块
- log_compat
- setting_conflict_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_prompt_context_setting_propagation.py
- tests/test_quality_setting_evidence_edges.py
- tests/test_setting_chapter_binding.py
- core/tests/test_round5_regressions.py
