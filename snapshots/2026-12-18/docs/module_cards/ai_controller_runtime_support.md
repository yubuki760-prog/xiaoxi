# 模块卡 · core/ai_controller_runtime_support

> 源: `core/ai_controller_runtime_support.py` · 296 行 · 卡生成于 mtime 1797003969
> 职责: AIController 检索、人格、任务定位与实时反馈辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_reverse_lookup_task_id` L10
- def `_try_bind_module_function` L18
- def `_collect_personality_fallback_stats` L38
- def `_read_thinking_log_lines` L55
- def `_build_task_plan_data_from_spec` L65
- def `_sanitize_spec_list_fields` L84
- def `_llm_semantic_select` L97
- def `_collect_matched_ids` L117
- def `_rank_settings_by_matches` L127
- def `_build_agent_planning_prompt` L139
- def `_get_active_via_planner` L160
- def `_active_task_by_project_scan` L168
- def `_try_route_unimplemented_rank_caps` L184
- def `_try_route_unimplemented_exec_best` L204
- def `_generate_live_rewrite_feedback_profile` L225
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_capability_gap_mixin
- ai_controller_runtime_mixin

## 它依赖的 core 模块
- config
- dynamic_narrative_profile

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_task_project_reverse_lookup.py
