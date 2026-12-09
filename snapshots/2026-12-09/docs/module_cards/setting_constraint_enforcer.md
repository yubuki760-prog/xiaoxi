# 模块卡 · core/setting_constraint_enforcer

> 源: `core/setting_constraint_enforcer.py` · 476 行 · 卡生成于 mtime 1796283024
> 职责: 设定约束执行器（SettingConstraintEnforcer）。

## 入口符号（行号定位用，禁止整读源码）
- class `SettingConstraintEnforcer` L225
- def `_card_text` L45
- def `_split_sentences` L64
- def `_extract_hard_rules` L69
- def `_extract_numbers` L81
- def `_num_unit` L99
- def `_extract_time_lines` L104
- def `_card_names` L121
- def `_parse_forbidden_terms` L133
- def `_forbidden_violations` L142
- def `_unique_units` L156
- def `_numeric_violations` L162
- def `_dedup_violations` L187
- def `_coverage_score` L198
- def `_check_card` L203
- def `get_setting_constraint_enforcer` L468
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
- core/tests/test_round5_regressions.py
