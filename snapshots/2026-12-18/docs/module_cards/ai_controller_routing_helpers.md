# 模块卡 · core/ai_controller_routing_helpers

> 源: `core/ai_controller_routing_helpers.py` · 1503 行 · 卡生成于 mtime 1796837847
> 职责: AIController 路由编排与规格迭代评估辅助（阶段二拆分）。

## 入口符号（行号定位用，禁止整读源码）
- class `ContextAccumulator` L21
- def `_spec_anchor_word_count` L75
- def `_ies_call_llm` L91
- def `_ies_llm_exc_log` L150
- def `_ies_fallback_title` L165
- def `_ies_history_creative` L179
- def `_ies_apply_fallback` L194
- def `_ies_empty_fallback` L239
- def `_ies_final_allow_brainstorm` L273
- def `_ies_build_exclusion_prompt` L282
- def `_ies_detect_thermal_empty` L295
- def `_ies_notify_thermal_once` L314
- def `_ies_iter_cool_down` L336
- def `_ies_tally_str_field` L387
- def `_ies_tally_list_field` L410
- def `_ies_tally_empty_result` L438
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_spec_extraction_mixin
- ai_controller_spec_support

## 它依赖的 core 模块
- ai_controller_demand_helpers
- authoritative_path_engine
- config
- fallback_trace
- genre_awareness
- project_guidance_pack
- prose_author_directives
- prose_style_policy
- resource_reuse_engine
- safe_exceptions

## 读取的配置键
- `ASK_AI_TOTAL_BUDGET`

## 相关测试
- tests/test_chat_learning_application_service.py
- tests/test_demand_route_fidelity.py
- tests/test_legacy_self_portrait_evidence.py
- tests/test_writing_chat_command_route.py
