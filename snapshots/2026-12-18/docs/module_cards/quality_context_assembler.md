# 模块卡 · core/quality_context_assembler

> 源: `core/quality_context_assembler.py` · 442 行 · 卡生成于 mtime 1797516761
> 职责: 统一质检上下文、全文检查覆盖与报告来源元数据。

## 入口符号（行号定位用，禁止整读源码）
- class `ContentChunk` L358
- def `_read_json` L33
- def `_digest` L37
- def `_block_status` L42
- def `_merge_disk_outline` L50
- def `_normalise_chapters` L63
- def `_load_outline` L78
- def `_card_files` L93
- def `_normalise_card` L105
- def `_outline_cards` L120
- def `_read_card` L129
- def `_load_cards` L144
- def `_load_foreshadows` L165
- def `_target_invalidation` L173
- def `_projection_entry` L181
- def `_unavailable_projections` L195
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_run_recovery_support
- memory_projection_rebuild
- quality_inspection_runtime
- quality_result_merger

## 它依赖的 core 模块
- chapter_state_store
- lore_revelation_evidence
- outline_chapter_rows
- quality_chunk_result_support
- quality_foreshadow_view
- safe_utils
- story_constraints

## 读取的配置键
- （无）

## 相关测试
- tests/test_inspection_coverage.py
- tests/test_long_form_audit_layers.py
- tests/test_memory_projection_rebuild.py
- tests/test_outline_volume_normalisation.py
- tests/test_quality_context_contract.py
