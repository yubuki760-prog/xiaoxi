# 模块卡 · core/character_timeline_entries

> 源: `core/character_timeline_entries.py` · 996 行 · 卡生成于 mtime 1797487538
> 职责: 角色动态档案数据层（P2）。

## 入口符号（行号定位用，禁止整读源码）
- def `_to_int` L62
- def `_name_list` L70
- def `_str_field` L78
- def `normalize_entry` L87
- def `normalize_entries` L123
- def `_normalize_status` L141
- def `_normalize_lifecycle_item` L149
- def `normalize_lifecycle` L168
- def `_asset_name_match` L184
- def `resolve_asset_status` L194
- def `inherit_stage_assets` L221
- def `_shared_bigrams` L247
- def `_content_equivalent` L253
- def `_text_hits` L261
- def `_lineage_related` L266
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_final_audit
- book_narrative_candidates
- fact_pipeline

## 它依赖的 core 模块
- character_verify_parsing
- fact_candidate_contract
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_fact_evidence.py
- tests/test_character_arc_tracker.py
- tests/test_character_timeline_input_resilience.py
- tests/test_character_timeline_model.py
- tests/test_character_timeline_verify.py
