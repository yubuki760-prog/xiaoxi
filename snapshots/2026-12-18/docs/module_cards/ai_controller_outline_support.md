# 模块卡 · core/ai_controller_outline_support

> 源: `core/ai_controller_outline_support.py` · 543 行 · 卡生成于 mtime 1797439698
> 职责: AIController 大纲就绪、恢复、生成与确认的无状态辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_outline_offline_fallback` L37
- def `_outline_service_for` L47
- def `_outline_exists_via_manager` L54
- def `_outline_exists_on_disk` L68
- def `_pending_outline_plan_outline_file_exists` L84
- def `_pending_outline_plan_fix_project_dir` L109
- def `_pending_outline_plan_sum_vol_chapters` L125
- def `_pending_outline_plan_fix_total_chapters` L137
- def `_pending_outline_plan_fix_status` L162
- def `_pending_outline_plan_repair_status` L182
- def `_pending_outline_plan_ex_hash` L197
- def `_pending_outline_plan_active_pid_matches` L204
- def `_pending_outline_plan_active_tier` L218
- def `_pending_outline_plan_collect_candidates` L232
- def `_pending_outline_plan_extract_hash` L246
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_intent_state_mixin
- ai_controller_outline_actions_mixin
- ai_controller_runtime_mixin

## 它依赖的 core 模块
- degradation_contract
- fallback_trace
- intent_analyzer
- outline_application_service
- outline_generation_flow_support
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
- tests/test_outline_support_input_resilience.py
- test_50w/test_45_governance_engines.py
