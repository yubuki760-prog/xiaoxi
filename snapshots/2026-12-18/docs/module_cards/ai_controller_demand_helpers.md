# 模块卡 · core/ai_controller_demand_helpers

> 源: `core/ai_controller_demand_helpers.py` · 343 行 · 卡生成于 mtime 1797422494
> 职责: AIController 需求动作编排与中途字数变更（等价迁出）。

## 入口符号（行号定位用，禁止整读源码）
- def `_word_count_target_consume` L43
- def `_combined_demand_handlers` L50
- def `_demand_for_action` L98
- def `_demand_for_genre` L108
- def `_demand_for_setting` L117
- def `_run_combined_demand_if_needed` L134
- def `_demand_project_dir` L154
- def `_execute_demand_actions` L160
- def `_single_done_response` L191
- def `_single_action_response` L206
- def `_demand_result_lines` L220
- def `_pre_intent_demand_route` L236
- def `_persist_parse_warnings` L256
- def `_parse_demand` L276
- def `_demand_type_and_confidence` L295
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_routing_helpers

## 它依赖的 core 模块
- demand_action_store
- demand_application_service
- demand_route_policy
- plan_manifest
- user_demand_parser
- word_count_demand_consumption

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_helper_extraction.py
- tests/test_demand_action_idempotency.py
- tests/test_demand_real_cas_conflict.py
- tests/test_word_count_demand_input.py
