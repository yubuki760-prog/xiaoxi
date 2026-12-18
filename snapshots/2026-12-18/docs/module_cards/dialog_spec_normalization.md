# 模块卡 · core/dialog_spec_normalization

> 源: `core/dialog_spec_normalization.py` · 153 行 · 卡生成于 mtime 1797137694
> 职责: DialogAnalyzer 的提取结果规整；保留影响创作的额外字段。

## 入口符号（行号定位用，禁止整读源码）
- def `valid_positive_int` L12
- def `_raw_requirement_lines` L22
- def `protect_negated_requirements` L43
- def `restore_negated_requirements` L55
- def `filter_dialog_text` L61
- def `user_messages_text` L70
- def `positive_user_detail_sentences` L84
- def `preserve_forbidden_constraints` L94
- def `_normalized_base` L102
- def `_merge_raw_requirements` L114
- def `_derive_chapters` L131
- def `normalize_extracted_spec` L136

## 调用方（谁 import 它）
- dialog_analyzer

## 它依赖的 core 模块
- anachronism_filter
- demand_semantic_contract
- safe_utils
- spec_schema

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
