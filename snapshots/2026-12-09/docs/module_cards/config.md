# 模块卡 · core/config

> 源: `core/config.py` · 1619 行 · 卡生成于 mtime 1796566832
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_get_cooldown_remaining` L80
- def `_wait_for_cooldown` L94
- def `_mark_llm_call_ended` L115
- def `init_directories` L604
- def `_is_oom_error` L630
- def `_apply_oom_fallback` L636
- def `normalize_llm_options` L663
- def `_apply_llm_cooldown` L709
- def `_is_json_truncated` L727
- def `_is_truncated_or_empty` L786
- def `split_and_merge_call` L824
- def `_default_chat_model` L950
- def `_call_ollama_safe_original` L965
- def `call_ollama_json` L983
- def `get_db_connection` L997
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- action_executor
- ai_controller
- ai_controller_chapter_actions_mixin
- ai_controller_chapter_support
- ai_controller_chat_error_support
- ai_controller_chat_support
- ai_controller_component_init_mixin
- ai_controller_helpers
- ai_controller_history_state_mixin
- ai_controller_intent_state_mixin
- …共 114 个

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
- tests/test_architecture_contract.py
- tests/test_arch_dep_graph.py
- tests/test_author_prose_directives.py
- tests/test_c2_quality_no_fallback.py
