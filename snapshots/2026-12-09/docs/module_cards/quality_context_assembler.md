# 模块卡 · core/quality_context_assembler

> 源: `core/quality_context_assembler.py` · 446 行 · 卡生成于 mtime 1796722893
> 职责: 统一质检上下文、全文检查覆盖与报告来源元数据。

## 入口符号（行号定位用，禁止整读源码）
- class `ContentChunk` L333
- def `_read_json` L29
- def `_digest` L33
- def `_block_status` L38
- def `_merge_disk_outline` L46
- def `_normalise_chapters` L59
- def `_load_outline` L71
- def `_card_files` L86
- def `_normalise_card` L98
- def `_outline_cards` L113
- def `_read_card` L122
- def `_load_cards` L137
- def `_load_foreshadows` L158
- def `_projection_entry` L166
- def `_unavailable_projections` L180
- def `_projection_slice` L186
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_run_recovery_support
- memory_projection_rebuild
- quality_inspection_runtime

## 它依赖的 core 模块
- chapter_state_store
- quality_foreshadow_view
- story_constraints

## 读取的配置键
- （无）

## 相关测试
- tests/test_inspection_coverage.py
- tests/test_long_form_audit_layers.py
- tests/test_memory_projection_rebuild.py
- tests/test_quality_context_contract.py
- tests/test_quality_report_trust.py
