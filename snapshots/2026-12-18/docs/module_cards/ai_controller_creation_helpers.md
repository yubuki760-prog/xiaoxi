# 模块卡 · core/ai_controller_creation_helpers

> 源: `core/ai_controller_creation_helpers.py` · 404 行 · 卡生成于 mtime 1797397533
> 职责: AIController 立项/题材/字数解析辅助（从 ai_controller 等价迁出）。

## 入口符号（行号定位用，禁止整读源码）
- def `_looks_like_minimal_creation_request` L21
- def `_match_explicit_genre_label` L58
- def `_match_genre_in_text` L77
- def `_dynamic_infer_genre` L85
- def `_infer_genre_from_prompt` L103
- def `_generate_default_protagonist_name` L129
- def `_generate_genre_aware_defaults` L159
- def `_safe_int_str_head` L182
- def `_safe_int_str_tail` L206
- def `_safe_int` L228
- def `_positive_word_count` L255
- def `_minimal_creation_identity` L261
- def `_mci_default_main_character` L275
- def `_creation_detail_text` L293
- def `_merge_minimal_creation_core_details` L308
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_intent_state_mixin
- ai_controller_intent_support
- ai_controller_runtime_mixin
- project_creation_service
- word_count_demand_consumption

## 它依赖的 core 模块
- dynamic_genre_adapter
- genre_awareness
- project_creation_quality_enhancer
- safe_exceptions
- safe_utils
- spec_schema
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_helper_extraction.py
- tests/test_creation_helpers_input_resilience.py
- tests/test_genre_soften_p2.py
