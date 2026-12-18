# 模块卡 · core/authoring_meta_filter

> 源: `core/authoring_meta_filter.py` · 313 行 · 卡生成于 mtime 1796979161
> 职责: 创作元指令纯净化规则；不依赖其他 core 模块，供提示与运行时复用。

## 入口符号（行号定位用，禁止整读源码）
- def `is_authoring_meta_instruction` L46
- def `_is_orphaned_meta_rule` L60
- def `_clean_meta_piece` L67
- def `_tidy_cleaned_text` L79
- def `_strip_meta_json_strings` L87
- def `_strip_meta_clauses` L109
- def `_clean_string_field` L123
- def `_clean_string_list` L132
- def `_clean_card_nested` L149
- def `_clean_card_list_values` L164
- def `_clean_card` L172
- def `_clean_fact_fields` L179
- def `_card_fingerprint` L190
- def `_is_empty_meta_card` L196
- def `_clean_card_collections` L206
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- authoring_meta_quarantine
- authoring_meta_runtime

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_runtime_guards.py
