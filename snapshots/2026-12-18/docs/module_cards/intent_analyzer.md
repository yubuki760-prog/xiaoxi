# 模块卡 · core/intent_analyzer

> 源: `core/intent_analyzer.py` · 1114 行 · 卡生成于 mtime 1797497463
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `IntentAnalyzer` L545
- def `_cn_to_int` L27
- def `normalize_intent_text` L55
- def `is_imperative_command` L84
- def `_clause_intents` L139
- def `_append_unsubsumed_intents` L154
- def `detect_multi_instructions` L165
- def `_ai_classify_rule_llm` L182
- def `_ai_classify_fewshot` L207
- def `_rule_evidence_features` L224
- def `_top2_gap` L241
- def `_argmax` L249
- def `_dynamic_base_weights` L259
- def `_fewshot_anti_mute` L273
- def `_ai_compute_weights` L283
- def `_ai_fuse_scores` L322
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_helpers
- ai_controller_outline_support
- chapter_range_policy

## 它依赖的 core 模块
- config
- constants
- dialogue_state
- fallback_trace
- intent_classifier_fewshot
- intent_schema
- log_compat
- rule_intent_classifier
- safe_utils
- xiaoxi_engine.base

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_intent_params_integrity.py
- tests/test_chapter_range_parsing.py
- tests/test_import_cycles.py
- tests/test_intent_evaluation_no_project.py
- tests/test_intent_nonimperative_guard.py
