# 模块卡 · core/book_export_service

> 源: `core/book_export_service.py` · 525 行 · 卡生成于 mtime 1797426766
> 职责: 合订/分章导出：状态矩阵、hash manifest、失败清单与原子写出。

## 入口符号（行号定位用，禁止整读源码）
- class `ExportChapter` L30
- class `ExportResult` L46
- def `eligibility` L63
- def `_chapter_from_state` L73
- def `_checked_state_problem` L98
- def `_chapter_from_checked` L119
- def `load_export_chapters` L134
- def `_last_chapter_number` L163
- def `_last_registered_chapter_number` L169
- def `_read_legacy_body` L192
- def `apply_project_problems` L197
- def `export_project` L214
- def `_discovered_last_chapter` L253
- def `_append_planned_missing` L263
- def `_word_count_report` L280
- def `_write_chapter_file` L298
- def `_build_export_manifest` L308
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_writing_entry_mixin
- book_audit_chapter_loader
- book_final_audit
- book_run_export

## 它依赖的 core 模块
- book_export_chapter_view
- book_export_eligibility
- book_export_headings
- book_export_planning
- book_export_project_title
- book_export_verification
- chapter_lifecycle
- chapter_state_store
- path_utils
- plan_manifest

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac12_export_matrix.py
- tests/test_book_export_format_identity.py
- tests/test_book_export_heading.py
- tests/test_book_export_plan_conflict.py
- tests/test_book_export_project_scope.py
