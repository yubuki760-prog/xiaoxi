# 模块卡 · core/ai_controller_demand_helpers

> 源: `core/ai_controller_demand_helpers.py` · 408 行 · 卡生成于 mtime 1796632114
> 职责: AIController 需求动作编排与中途字数变更（等价迁出）。

## 入口符号（行号定位用，禁止整读源码）
- def `_word_count_target_consume` L8
- def `_word_count_consume_error` L33
- def `_apply_memory_word_count` L42
- def `_apply_manifest_word_count` L53
- def `_ensure_plan_manifest_initialized` L83
- def `_word_count_effect_key` L101
- def `_combined_demand_handlers` L113
- def `_demand_for_action` L161
- def `_demand_for_genre` L171
- def `_demand_for_setting` L180
- def `_run_combined_demand_if_needed` L197
- def `_demand_project_dir` L217
- def `_execute_demand_actions` L223
- def `_single_done_response` L254
- def `_single_action_response` L269
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_routing_helpers

## 它依赖的 core 模块
- demand_action_store
- demand_application_service
- plan_manifest
- plan_numeric_policy
- plan_revision_service
- user_demand_parser

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_helper_extraction.py
- tests/test_demand_action_idempotency.py
- tests/test_demand_real_cas_conflict.py
