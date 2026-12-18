# 模块卡 · core/intent_schema

> 源: `core/intent_schema.py` · 456 行 · 卡生成于 mtime 1797482418
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `IntentMeta` L25
- def `_chapter_integer_text` L56
- def `_chapter_integer_value` L68
- def `_chapter_positive_int` L77
- def `_normalize_target_chapters` L83
- def `normalize_chapter_intent_params` L102
- def `build_state_matrix` L301
- def `build_action_registry` L314
- def `build_llm_intent_definitions` L325
- def `map_legacy_intent` L345
- def `_check_fallback_chain` L353
- def `_fewshot_intent_keys` L365
- def `_check_fewshot_key` L377
- def `_check_one_intent` L393
- def `validate_intent_schema` L416
- def `assert_intent_schema_ok` L437
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_chapter_actions_support
- ai_controller_event_governance_mixin
- ai_controller_intent_state_mixin
- ai_controller_outline_actions_mixin
- chapter_range_policy
- intent_analyzer

## 它依赖的 core 模块
- intent_classifier_fewshot

## 读取的配置键
- （无）

## 相关测试
- tests/test_architecture_characterization.py
- tests/test_chapter_range_parsing.py
- tests/test_intent_evaluation_no_project.py
