# 模块卡 · core/user_demand_parser

> 源: `core/user_demand_parser.py` · 2266 行 · 卡生成于 mtime 1796634228
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `UserDemandParser` L265
- def `_cn_to_int` L56
- def `_word_count_from_pattern` L130
- def `_semantic_length_score` L151
- def `_semantic_punctuation_score` L159
- def `_semantic_logic_score` L166
- def `_semantic_entity_score` L171
- def `_context_genre_score` L181
- def `_context_setting_score` L190
- def `_context_overlap_score` L196
- def `_text_has_any` L203
- def `_indicator_score` L207
- def `_matched_indicators` L211
- def `_plot_exclusion_penalty` L218
- def `_find_merge_partner` L227
- def `_history_success_bonus` L249
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_helpers
- ai_controller_demand_support
- tests.test_p2_front_stage
- user_demand_analysis_mixin

## 它依赖的 core 模块
- event_emit_mixin
- paths
- safe_exceptions
- safe_utils
- spec_schema
- user_demand_action_mixin
- user_demand_analysis_mixin
- user_demand_models

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_contract_envelope.py
- tests/test_demand_real_cas_conflict.py
- tests/test_demand_route_fidelity.py
- core/tests/test_p2_front_stage.py
