# 模块卡 · core/spec_schema

> 源: `core/spec_schema.py` · 421 行 · 卡生成于 mtime 1796380164
> 职责: 设定规格闸门（Spec Contract Gate）— 架构级根治“一点错、处处错”。

## 入口符号（行号定位用，禁止整读源码）
- def `_normalize_pronoun` L70
- def `_looks_like_poisoned_text` L101
- def `normalize_spec` L122
- def `spec_has_required_core` L204
- def `_counts_int` L242
- def `_mask_span` L248
- def `_match_count` L253
- def `_derive_missing_counts` L263
- def `_maybe_wan_value` L278
- def `_chapters_value` L283
- def `_extract_total_words` L289
- def `_numeric_record` L306
- def `_mark_derived_numeric_source` L318
- def `extract_colloquial_counts_with_evidence` L348
- def `extract_colloquial_counts` L392
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_creation_helpers
- dialog_analyzer
- project_creation_service
- spec_persistence_manager
- task_planner
- user_demand_parser

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_colloquial_number_extraction.py
- tests/test_demand_source_provenance.py
