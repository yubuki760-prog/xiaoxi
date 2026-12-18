# 模块卡 · core/ai_controller_history_helpers

> 源: `core/ai_controller_history_helpers.py` · 321 行 · 卡生成于 mtime 1797339867
> 职责: AIController 历史消息设定抽取与合并辅助（等价迁出）。

## 入口符号（行号定位用，禁止整读源码）
- def `_history_text_items` L13
- def `_dynamic_category_for_setting` L24
- def `_dynamic_categories_multi` L35
- def `_is_acceptance_message` L67
- def `_is_generic_command_sentence` L78
- def `_setting_subject` L86
- def `_is_override_sentence` L149
- def `_apply_setting_overrides` L154
- def `_split_setting_sentences` L174
- def `_collect_accepted_assistant_evidence` L190
- def `_build_extracted_setting` L202
- def `_extract_history_setting_items` L219
- def `_extract_dynamic_settings_from_history` L240
- def `_append_dynamic_core_details` L260
- def `_append_dynamic_surface_settings` L269
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_spec_extraction_mixin
- ai_controller_spec_helpers

## 它依赖的 core 模块
- genre_awareness

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_helper_extraction.py
- tests/test_history_merge_idempotency.py
