# 模块卡 · core/ai_controller

> 源: `core/ai_controller.py` · 11881 行 · 卡生成于 mtime 1796043210
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `DialogueState` L125
- class `Intent` L132
- class `ContextAccumulator` L147
- class `AIController` L1055
- def `_looks_like_minimal_creation_request` L233
- def `_infer_genre_from_prompt` L270
- def `_generate_default_protagonist_name` L317
- def `_generate_genre_aware_defaults` L373
- def `_safe_int` L408
- def `_merge_minimal_creation_defaults` L498
- def `_history_text_items` L592
- def `_dynamic_category_for_setting` L608
- def `_dynamic_categories_multi` L619
- def `_is_acceptance_message` L651
- def `_is_generic_command_sentence` L662
- def `_setting_subject` L670
- def `_is_override_sentence` L733
- def `_apply_setting_overrides` L738
- def `_split_setting_sentences` L758
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- gui
- tests.test_p2_back_stage

## 它依赖的 core 模块
- action_executor
- ai_controller_helpers
- authoritative_path_engine
- capability_association_hub
- capability_registry
- chapter_card_manager
- chapter_generator
- chapter_persistence_subscriber
- chapter_title_generator
- character_relationship_graph

## 读取的配置键
- `ASK_AI_TOTAL_BUDGET`
- `AUTO_OUTLINE_AFTER_CREATION`
- `CHARACTER_FILE`
- `CHAR_FILE`
- `CHAT_MAX_OUTPUT_TOKENS`
- `CHAT_RESPONSE_BUDGET`
- `CHAT_TIMEOUT`
- `CONFLICT_FILE`
- `DISK_CACHE_ENABLED`
- `ENABLE_DEEP_LORE_GENERATION`

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_ai_controller_arc_routing.py
- tests/test_ai_controller_capability_routing.py
- tests/test_c2_quality_no_fallback.py
- tests/test_card_processor_wiring.py
