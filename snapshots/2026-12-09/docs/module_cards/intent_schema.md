# 模块卡 · core/intent_schema

> 源: `core/intent_schema.py` · 388 行 · 卡生成于 mtime 1792349068
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `IntentMeta` L23
- def `build_state_matrix` L233
- def `build_action_registry` L246
- def `build_llm_intent_definitions` L257
- def `map_legacy_intent` L277
- def `_check_fallback_chain` L285
- def `_fewshot_intent_keys` L297
- def `_check_fewshot_key` L309
- def `_check_one_intent` L325
- def `validate_intent_schema` L348
- def `assert_intent_schema_ok` L369

## 调用方（谁 import 它）
- ai_controller_event_governance_mixin
- ai_controller_intent_state_mixin
- intent_analyzer

## 它依赖的 core 模块
- intent_classifier_fewshot

## 读取的配置键
- （无）

## 相关测试
- tests/test_architecture_characterization.py
- tests/test_intent_evaluation_no_project.py
