# 模块卡 · core/character_timeline_entries

> 源: `core/character_timeline_entries.py` · 917 行 · 卡生成于 mtime 1796290812
> 职责: 角色动态档案数据层（P2）。

## 入口符号（行号定位用，禁止整读源码）
- def `_to_int` L59
- def `_str_field` L67
- def `normalize_entry` L76
- def `normalize_entries` L112
- def `_normalize_status` L130
- def `_normalize_lifecycle_item` L138
- def `normalize_lifecycle` L157
- def `_asset_name_match` L173
- def `resolve_asset_status` L183
- def `inherit_stage_assets` L210
- def `_shared_bigrams` L236
- def `_content_equivalent` L242
- def `_text_hits` L250
- def `_lineage_related` L255
- def `_conflict_of_one` L268
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_final_audit
- fact_pipeline

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_character_arc_tracker.py
- tests/test_character_timeline_model.py
- tests/test_character_timeline_verify.py
- tests/test_fact_evidence_anchor.py
