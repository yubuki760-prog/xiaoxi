# 模块卡 · core/intent_analyzer

> 源: `core/intent_analyzer.py` · 1046 行 · 卡生成于 mtime 1796401382
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `IntentAnalyzer` L536
- def `_cn_to_int` L27
- def `normalize_intent_text` L55
- def `is_imperative_command` L84
- def `detect_multi_instructions` L139
- def `_ai_classify_rule_llm` L178
- def `_ai_classify_fewshot` L198
- def `_rule_evidence_features` L215
- def `_top2_gap` L232
- def `_argmax` L240
- def `_dynamic_base_weights` L250
- def `_fewshot_anti_mute` L264
- def `_ai_compute_weights` L274
- def `_ai_fuse_scores` L313
- def `_ai_pick_primary` L343
- def `_ai_select_anchors` L352
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_helpers
- ai_controller_outline_support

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

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
- tests/test_intent_evaluation_no_project.py
- tests/test_intent_nonimperative_guard.py
