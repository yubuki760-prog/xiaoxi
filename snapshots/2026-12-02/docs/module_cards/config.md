# 模块卡 · core/config

> 源: `core/config.py` · 1575 行 · 卡生成于 mtime 1796040026
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_get_cooldown_remaining` L78
- def `_wait_for_cooldown` L92
- def `_mark_llm_call_ended` L113
- def `init_directories` L576
- def `_is_oom_error` L602
- def `_apply_oom_fallback` L608
- def `normalize_llm_options` L635
- def `_apply_llm_cooldown` L681
- def `_is_json_truncated` L699
- def `_is_truncated_or_empty` L758
- def `split_and_merge_call` L796
- def `_call_ollama_safe_original` L921
- def `call_ollama_json` L939
- def `get_db_connection` L953
- def `close_db_connection` L961
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- action_executor
- ai_controller
- ai_controller_helpers
- ai_self_upgrade_engine
- chapter_card_manager
- chapter_generator
- chapter_generator_patch
- chapter_writing_planner
- coherence_audit_scheduler
- constants
- …共 83 个

## 它依赖的 core 模块
- config_governance_engine
- paths
- prompt_manager
- schema_guard
- unified_error_handler
- xiaoxi_engine.pipeline.local_llm_server

## 读取的配置键
- `VERSION`

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_c2_quality_no_fallback.py
- tests/test_core_public_api.py
- tests/test_doubao_reader_opt_log_phantom.py
- tests/test_dynamic_core_protection_category_rules.py
