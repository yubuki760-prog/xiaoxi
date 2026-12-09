# 模块卡 · core/book_export_service

> 源: `core/book_export_service.py` · 511 行 · 卡生成于 mtime 1796574483
> 职责: 合订/分章导出：状态矩阵、hash manifest、失败清单与原子写出。

## 入口符号（行号定位用，禁止整读源码）
- class `ExportChapter` L25
- class `ExportResult` L41
- def `eligibility` L58
- def `_eligibility_rejection` L64
- def `_quality_eligibility_rejection` L83
- def `load_export_chapters` L89
- def `_load_planned_total` L148
- def `_task_plan_totals_from_payload` L175
- def `_planned_total_from_payload` L195
- def `_last_chapter_number` L212
- def `_last_registered_chapter_number` L218
- def `_read_legacy_body` L241
- def `export_project` L246
- def `_discovered_last_chapter` L290
- def `_append_planned_missing` L300
- def `_word_count_report` L317
- def `_write_chapter_file` L335
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_writing_entry_mixin
- book_final_audit
- book_run_export

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store
- path_utils
- plan_manifest
- project_layout
- projection_receipts
- word_count_reconciliation

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_export_service.py
- tests/test_core_fortress_snapshot.py
- tests/test_revision_projection_export_e2e.py
- tests/test_task15_e2e_state_export.py
- tests/test_task15_review_export.py
