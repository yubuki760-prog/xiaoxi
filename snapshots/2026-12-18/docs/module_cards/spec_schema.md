# 模块卡 · core/spec_schema

> 源: `core/spec_schema.py` · 443 行 · 卡生成于 mtime 1797420765
> 职责: 设定规格闸门（Spec Contract Gate）— 架构级根治“一点错、处处错”。

## 入口符号（行号定位用，禁止整读源码）
- def `_normalize_pronoun` L70
- def `_looks_like_poisoned_text` L101
- def `_normalize_int_fields` L122
- def `_normalize_pronoun_field` L138
- def `_normalize_text_fields` L147
- def `_valid_list_item` L167
- def `_normalize_list_fields` L177
- def `normalize_spec` L200
- def `spec_has_required_core` L223
- def `_counts_int` L264
- def `_mask_span` L270
- def `_match_count` L275
- def `_derive_missing_counts` L285
- def `_maybe_wan_value` L300
- def `_chapters_value` L305
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_creation_helpers
- dialog_analyzer
- dialog_spec_normalization
- project_creation_service
- spec_persistence_manager
- task_planner
- user_demand_parser
- word_count_demand_consumption

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_colloquial_number_extraction.py
- tests/test_demand_source_provenance.py
- tests/test_spec_schema_input_resilience.py
