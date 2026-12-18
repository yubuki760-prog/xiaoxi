# 模块卡 · core/memory_projection_rebuild

> 源: `core/memory_projection_rebuild.py` · 380 行 · 卡生成于 mtime 1797414553
> 职责: 从当前 accepted 正文重建章节记忆投影。

## 入口符号（行号定位用，禁止整读源码）
- def `_now` L34
- def `_read` L38
- def `_write` L46
- def `_text` L53
- def `_add_name` L57
- def `_known_character_names` L66
- def `_normalise_foreshadows` L89
- def `_default_extractor` L110
- def `rebuild_project_memory` L126
- def `_store_summary` L152
- def `_last_seen_chapter` L162
- def `_store_characters` L169
- def `_upsert_by_id` L191
- def `_reconciled_timeline_events` L203
- def `_store_events` L219
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_accepted_effects
- chapter_accepted_fact_effects
- projection_foreshadow_recovery
- projection_rebuilders

## 它依赖的 core 模块
- chapter_generator
- chapter_state_store
- memory_fact_normalization
- memory_projection_targets
- memory_timeline_integrity
- projection_fact_rebuild
- quality_context_assembler
- safe_utils
- summary_projection_recovery
- verified_fact_memory_projection

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_fact_snapshot_projection.py
- tests/test_memory_projection_integrity.py
- tests/test_memory_projection_rebuild.py
- tests/test_projection_rebuilders.py
