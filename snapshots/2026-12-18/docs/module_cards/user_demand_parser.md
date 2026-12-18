# 模块卡 · core/user_demand_parser

> 源: `core/user_demand_parser.py` · 2207 行 · 卡生成于 mtime 1797422924
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `UserDemandParser` L241
- def `_semantic_length_score` L136
- def `_semantic_punctuation_score` L144
- def `_semantic_logic_score` L151
- def `_semantic_entity_score` L156
- def `_context_genre_score` L166
- def `_context_setting_score` L175
- def `_context_overlap_score` L181
- def `_text_has_any` L188
- def `_indicator_score` L192
- def `_matched_indicators` L196
- def `_plot_exclusion_penalty` L203
- def `_find_merge_partner` L212
- def `_history_success_bonus` L225
- def `parse_user_demand` L2130
- def `quick_classify_demand` L2141
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_helpers
- ai_controller_demand_support
- tests.test_p2_front_stage

## 它依赖的 core 模块
- event_emit_mixin
- paths
- safe_exceptions
- spec_schema
- user_demand_action_mixin
- user_demand_analysis_mixin
- user_demand_models
- user_demand_word_count
- user_word_count_parser

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_action_chat_routing.py
- tests/test_demand_contract_envelope.py
- tests/test_demand_real_cas_conflict.py
- tests/test_demand_route_fidelity.py
- tests/test_extended_import_cycles.py
